 # AutoPilot-ML — Robustness & Intelligence Roadmap

Goal: bring the agent pipeline (Supervisor, ProjectManager, MLEngineer, BackendEngineer,
FrontendEngineer, Reviewer, Integration) up to the reliability standard of Cursor /
Claude Code — able to take on any task and self-correct with real context, instead of
retrying blind.

---

## 1. Critical bugs found in the current codebase

Fix these regardless of any architecture change — they actively block correctness today.

### 1.1 Self-correction loops don't see the code they're correcting
`ml_engineer.py`, `backend_engineer.py`, `frontend_engineer.py` all rebuild the retry
prompt from just the error message:

```python
prompt = f"The code you generated had a syntax error:\n{error_msg}\n\nPlease fix the error..."
```

Since `llm_service.chat(...)` is a stateless single-turn call, the model never sees the
code it supposedly wrote. Every "retry" is a blind regeneration, not a targeted fix.

**Fix:** carry the previous code (or files dict) into the next prompt, or better — use
real multi-turn messages: `[system, user(task), assistant(bad code), user(error), ...]`.

### 1.2 `dataset_available` dependency is self-referential
In `supervisor.py`, ML steps require `state.artifacts["dataset_available"]` — but the
*only* place that ever sets it is `ml_engineer.run()`, at the end of a successful run.
The ML step can never satisfy its own precondition on a fresh run, so it gets skipped
or fails immediately every time this path is used.

**Fix:** a dedicated `data_resolution` step runs first and sets this flag before ML
training ever starts (see Section 3).

### 1.3 `ReviewerAgent` and `PromptEngineerAgent` are dead code
Neither appears in `SupervisorAgent.agent_registry`, and `execute_plan` never calls
`reviewer.run()` or `enhance_prompt()`. No generated app is ever actually reviewed, and
vague prompts never get expanded before planning.

**Fix:** wire both into whichever orchestrator is kept (Section 4).

### 1.4 Fallback plans silently skip packaging and review
Every template in `categories.py` omits an `integration_agent` step — only the
hand-written few-shot example in `PLAN_SYSTEM_PROMPT` includes packaging. Any time
`create_plan` falls back to a template (which happens on any planning exception), the
resulting app never gets Dockerized, zipped, or reviewed.

**Fix:** append integration + review steps programmatically after plan creation,
regardless of whether the plan came from the LLM or a template.

### 1.5 Non-Docker execution isn't a real sandbox
`_execute_restricted` in `ml_engineer.py` runs LLM-generated code directly on the host
with only cleared env vars — no filesystem, network, or process isolation.

**Fix:** one hardened sandbox path only. If Docker is unavailable, refuse to execute
and say so, rather than silently downgrading to unsandboxed execution.

### 1.6 Reviewer fails open
On any internal error, `ReviewerAgent.run()` returns `approved=True,
feedback="Review failed, bypassed."` — the one safety gate defaults to "ship it" when
it breaks.

**Fix:** fail closed, or fall back to static analysis (`bandit`/`ruff`/`eslint`)
instead of blind approval.

---

## 2. The core architecture shift: retry loop → agentic loop

The underlying reason retries don't help much: each engineer agent is a **fixed
pipeline** (generate full file → validate externally → fresh single-turn prompt with
just the error → repeat). Cursor/Claude Code-style agents are **tool-using loops with
persistent context** — one continuous conversation where the model reads files, makes
targeted edits, runs tests, sees real output, and decides what to do next.

```python
def run_agentic_loop(system_prompt, task, tools, sandbox, max_iterations=10, max_cost=None):
    messages = [{"role": "system", "content": system_prompt},
                {"role": "user", "content": task}]
    for i in range(max_iterations):
        response = llm_service.chat_with_tools(messages, tools=tools, model_tier=pick_tier(i))
        messages.append(response.to_message())          # reasoning + tool calls stay in context

        if response.is_done():
            return finalize(messages)

        for call in response.tool_calls:
            result = sandbox.execute_tool(call)          # real execution, structured result
            messages.append(tool_result_message(call.id, result))

        if budget_exceeded(messages, max_cost):
            return escalate_or_abort(messages)
    return "max_iterations_exceeded"
```

**Toolsets per agent (all routed through one hardened sandbox):**

| Agent | Tools |
|---|---|
| `ml_engineer` | `read_file`, `apply_patch`, `run_command` (`python`, `pytest`), `inspect_dataset` |
| `backend_engineer` | `read_file`, `apply_patch`, `run_command` (`pytest`, `ruff`, `mypy`), `search_codebase` |
| `frontend_engineer` | `read_file`, `apply_patch`, `run_command` (`npm run build`, `eslint`, `tsc --noEmit`) |
| `reviewer` | `run_command` (`bandit`, `ruff`, `pytest`, `eslint`) — read-only, no write access |

**Stop regenerating whole files — apply patches instead:**

```python
def apply_patch(file_path, old_str, new_str):
    content = read(file_path)
    if content.count(old_str) != 1:
        return ToolResult(error="old_str not found or not unique — widen context")
    write(file_path, content.replace(old_str, new_str))
    return ToolResult(success=True)
```

Smaller diffs, cheaper tokens, and the tool itself rejects ambiguous edits instead of
silently corrupting the file.

**Verification becomes something the agent does, not something that happens to it:**
expose `run_tests`/`run_linter` as tools the model calls itself, mid-loop, returning
structured results (`{passed, failures: [{file, line, message}]}`), not a truncated
stderr blob.

**Escalate, don't just repeat:** if the same failure category survives two iterations
on the `"coding"` tier, bump to the strongest tier for the next attempt instead of
retrying identically.

**Close the loop on review:** Reviewer becomes the *last turn of the same conversation*,
not a separate approve/reject dead end. On rejection, its structured findings become
the next tool-result message in the engineer's own loop.

---

## 3. Dataset resolution: user-provided vs. synthetic

Resolve this once, explicitly, up front — everything downstream treats the result
identically regardless of which branch produced it.

```
state.dataset_path set AND file exists?
        │ no                          │ yes
        ▼                             ▼
  SYNTHETIC BRANCH              validate: parseable? non-empty?
        │                       min rows? readable encoding?
        │                             │ pass        │ fail
        │                             │             ▼
        │                             │      attempt repair (encoding/
        │                             │      delimiter sniff, drop bad
        │                             │      rows) — ONE try
        │                             │        │ fixed    │ still broken
        │                             ▼        ▼           │
        │                     USER-PROVIDED (validated)     │
        │                             │                     │
        └─────────────────────────────┼─────────────────────┘
                                       ▼
                    UNIFIED PROFILING (same code, same output
                    shape, regardless of source)
                                       ▼
                    QUALITY GATE: enough rows? target resolvable?
                    not degenerate?
                       │ pass                    │ fail
                       ▼                          ▼
              proceed to preprocessing   if user-provided → one
                                         synthetic fallback, with
                                         explicit warning
```

### New `SharedState` fields
```python
state.dataset_source: Literal["user_provided", "user_provided_repaired", "synthetic"]
state.dataset_resolution_log: list[str]
state.synthetic_spec: Optional["SyntheticDataSpec"]
```

### Synthetic data must be semantic, not `feature_0`/`feature_1`
Use the LLM once, cheaply, for structured output only (no code generation) to decide
what the columns *mean*; generate the actual numeric data deterministically in code
(numpy, optionally Faker for realistic categorical values).

```python
class SyntheticColumnSpec(BaseModel):
    name: str                              # e.g. "square_footage"
    dtype: Literal["numeric", "categorical", "boolean"]
    distribution: Literal["normal", "uniform", "lognormal", "categorical_choice"]
    params: dict
    correlated_with_target: bool

class SyntheticDataSpec(BaseModel):
    problem_type: Literal["regression", "classification"]
    target_name: str
    columns: list[SyntheticColumnSpec]
    n_rows: int = 500
    noise_level: float = 0.1
```

### The resolver
```python
def resolve_dataset(state: SharedState) -> SharedState:
    if state.dataset_path and os.path.exists(state.dataset_path):
        valid, df, reason = _validate_dataset_file(state.dataset_path)
        if valid:
            state.dataset_source = "user_provided"
            state.working_df = df
            return state

        repaired_df, repair_note = _attempt_repair(state.dataset_path, reason)
        if repaired_df is not None:
            state.dataset_source = "user_provided_repaired"
            state.working_df = repaired_df
            state.dataset_resolution_log.append(f"Repaired: {repair_note}")
            return state

        state.dataset_resolution_log.append(f"User file unusable ({reason}) — falling back to synthetic.")
        state.add_message("ml_engineer", f"Your dataset couldn't be used ({reason}) — generating a synthetic dataset instead.", "warning")

    spec = _generate_synthetic_spec(state.user_request, state.analysis)   # LLM, structured output
    state.synthetic_spec = spec
    state.working_df = _build_synthetic_dataframe(spec)                   # pure code, no LLM
    state.dataset_source = "synthetic"
    state.add_message("ml_engineer", f"No usable dataset provided — generated {spec.n_rows} synthetic rows matching your request.", "info")
    return state
```

`_validate_dataset_file` checks: parses, ≥~30 rows, ≥2 usable columns, not 100% null,
readable encoding. `_attempt_repair` is deliberately one try only (encoding sniff,
delimiter sniff, drop fully-null columns) — a safety net, not a general data-cleaning
engine.

### Wiring it in — also fixes Bug 1.2
```python
def build_plan(state: SharedState) -> list[dict]:
    plan = [{"name": "data_resolution", "agent": "ml_engineer", "resolver": resolve_dataset}]
    plan += llm_or_template_plan(state)
    plan = ensure_integration_and_review(plan)
    return plan
```
`data_resolution` runs first, unconditionally, and sets `dataset_available` itself —
so the real training step's dependency is satisfied by a step that runs *before* it,
not by itself.

### Transparency
- `add_message(...)` warning whenever falling back to synthetic (shown above)
- Carry `dataset_source` into the generated app's README: *"⚠️ Trained on synthetic
  data — replace with real data before production use."*
- Surface it in run-progress UI, not just logs

---

## 4. Data preprocessing hardening

Root cause of past preprocessing failures: an LLM hand-writes a full sklearn pipeline
blind, against data it's only seen via `df.head()`. Wide error surface — wrong dtypes,
mismatched null strategy, high-cardinality categoricals, misidentified target,
datetime-as-string, leakage from fitting before split, non-numeric regression target.

**Step 1 — Real profiling, not a `head()` peek:**
```python
profile = {
    "n_rows": len(df),
    "columns": [{
        "name": c, "dtype": str(df[c].dtype),
        "null_pct": df[c].isna().mean(),
        "n_unique": df[c].nunique(),
        "sample_values": df[c].dropna().head(3).tolist(),
        "is_likely_datetime": looks_like_datetime(df[c]),
        "is_likely_id": df[c].nunique() == len(df),
    } for c in df.columns],
    "duplicate_rows": df.duplicated().sum(),
    "target_candidate": target_col,
    "target_dtype": str(df[target_col].dtype) if target_col else None,
    "target_class_balance": df[target_col].value_counts(normalize=True).to_dict() if is_classification else None,
}
```

**Step 2 — Structured per-column plan before any code:**
```python
class ColumnPlan(BaseModel):
    name: str
    role: Literal["numeric", "categorical", "datetime", "id_drop", "target", "high_cardinality_drop"]
    impute_strategy: Optional[Literal["mean", "median", "mode", "constant"]]
    encoding: Optional[Literal["onehot", "ordinal", "target_encode"]]
```
Validate against the actual profile programmatically before any code runs (e.g. reject
`role="numeric"` for a column that's 90% non-numeric strings).

**Step 3 — Generate code from a tested template, parameterized by the plan:**
```python
def build_pipeline(column_plans: list[ColumnPlan]) -> ColumnTransformer:
    numeric = [c.name for c in column_plans if c.role == "numeric"]
    categorical = [c.name for c in column_plans if c.role == "categorical"]
    return ColumnTransformer([
        ("num", Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())]), numeric),
        ("cat", Pipeline([("impute", SimpleImputer(strategy="most_frequent")),
                          ("encode", OneHotEncoder(handle_unknown="ignore", max_categories=30))]), categorical),
    ])
```
The LLM's job shrinks to "classify these columns correctly" — much smaller and more
reliable than "write correct sklearn code blind." Fall back to full LLM-authored code
only for genuinely custom cases the template can't express.

**Step 4 — Fail fast:** run data-load + `.fit_transform()` on a 100-row sample before
a full training run.

**Step 5 — Validate output, not just exit code:**
```python
assert os.path.exists(model_path)
loaded = joblib.load(model_path)
assert "model" in loaded and "preprocessor" in loaded
assert not math.isnan(reported_metric) and 0 <= reported_metric <= (1 if is_classification else float("inf"))
```

---

## 5. Orchestration consolidation

- Two competing orchestrators exist today: LangGraph-style node functions in
  `project_manager.py` vs. the class-based `SupervisorAgent`. Pick one, delete the
  other — they use differently-shaped plan dicts and can drift independently.
- Unify the plan schema (steps, dependencies, agent) into a single Pydantic model used
  everywhere, so template-fallback and LLM-generated plans are structurally identical.
- Persist `execution_history` (even a simple table) instead of keeping it on the
  `SupervisorAgent` instance — otherwise `improve_plan_based_on_history` never has
  cross-run signal.
- Watch for shared mutable instance state (`execution_history`, cached
  `docker_available`) leaking across concurrent requests if agent instances are reused.

---

## 6. Guardrails for production-grade behavior

- **Run-level budget** — max tool calls / tokens / wall-clock enforced by the
  Supervisor across the *whole* run, not per-agent retry counts.
- **Tier escalation** — same failure twice on `"coding"` tier → escalate to the
  strongest tier for the next attempt.
- **Live task list** — status per step (`pending`/`running`/`done`/`blocked`) streamed
  as the run progresses, not just a final pass/fail. This is most of what makes an
  agent *feel* trustworthy while it works.
- **Category detection** — `detect_category()` (keyword counting) should only drive
  planning when structured LLM analysis fails; prefer the LLM's own `problem_type`
  when available.
- **Memory quality filtering** — `vector_memory.retrieve_similar` results feed few-shot
  prompts regardless of past outcome. Store and filter by success/quality so failed
  past runs don't get echoed back as "good examples."
- **De-duplicate code-extraction logic** — the markdown-fence-stripping regex is
  copy-pasted across `ml_engineer.py` and `backend_engineer.py`; factor into one
  shared utility.

---

## 7. Prove it actually works: eval harness

Build 15–20 representative prompts spanning each category in `categories.py`:
messy CSV with nulls, high-cardinality categoricals, wrong-typed target, tiny dataset,
huge dataset, vague one-line request, highly detailed request, no dataset at all.

Run the full pipeline on every change and track: did it complete, did the model
artifact validate, did review pass, how many retries/iterations it took. This is what
confirms robustness actually improved rather than just feeling like it did — and
catches the next `dataset_available`-style bug before it ships.

---

## 8. Suggested build order

1. **Phase 0 — Shared infrastructure:** one sandbox executor, `apply_patch` tool,
   `run_agentic_loop`, structured tool results everywhere.
2. **Phase 1 — Fix what's broken today:** Bugs 1.1–1.6 above (mostly deletions and
   rewiring; roughly a day of work).
3. **Phase 2 — Dataset resolution + preprocessing hardening:** Sections 3 and 4
   (1–2 days) — this directly targets the failure mode you've already hit.
4. **Phase 3 — Convert engineer agents onto the agentic loop,** starting with
   `backend_engineer` (already has AST + pytest, smallest lift), then
   `frontend_engineer`, then `ml_engineer`.
5. **Phase 4 — Orchestration consolidation:** pick one orchestrator, unify plan schema,
   move Reviewer to be the closing turn of each engineer's own loop.
6. **Phase 5 — Guardrails:** run-level budget, tier escalation, persisted execution
   history, live task list.
7. **Phase 6 — Eval harness:** build it alongside Phase 2 if possible, so every
   subsequent phase can be measured, not just assumed to help.

**Fastest path to a felt difference:** Phase 1 + Phase 2 Steps 1–3 (profiling +
structured column plan) before touching the full agentic-loop refactor. That
combination directly fixes the preprocessing failure and gets Reviewer actually
running, without needing tool-calling infrastructure in place first.
