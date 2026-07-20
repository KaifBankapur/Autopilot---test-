# AutoPilot-ML — IDE Build Blueprint
### Cursor-parity shell, real multi-agent backend, zero mock UI
### Written to be handed to an Antigravity agent, phase by phase

---

## 0. The decision everything else depends on

Look at what's actually in your 7 screenshots: Explorer + Outline + Timeline, a Search panel with regex/include/exclude, a Source Control panel with "Initialize Repository" / "Publish to GitHub", a full Extensions Marketplace with install counts and star ratings, an activity-bar overflow menu, and a custom Agent chat panel with mode switching and a model selector.

The first six of those are **not Cursor's innovation** — they're stock VS Code (Code - OSS) features. Cursor, Windsurf, and Antigravity itself are all forks of `microsoft/vscode`. That's not a shortcut, it's *the* professional approach, for one hard reason:

> Building a working Outline view means writing a language-server client. Building a working Timeline means writing a git-log provider. Building a working Extensions Marketplace means writing a VSIX installer, a sandboxed extension host, and a registry client. Doing all of that from scratch to "look like VS Code" is how you end up with the exact thing you said you don't want — a demo shell with fake panels.

So Phase 0's decision is: **fork `microsoft/vscode`, rebrand it, and spend 100% of your real engineering effort on the one thing that's actually new — the Agent panel wired to your six-agent backend.** Everything downstream in this plan assumes that decision. If you want a browser-based clone instead (no Electron, e.g. `code-server`/Theia base), say so and Phase 0 changes — the rest of the plan is materially different for that path, so I'm assuming desktop/Electron since that matches your "local-first" positioning in memory.

**One hard constraint to know now:** Microsoft's official Extensions Marketplace ToS forbids any non-Microsoft product from using it. This is precisely why Cursor, Windsurf, and VSCodium all point their gallery at **Open VSX** (`open-vsx.org`) instead. Your Extensions panel will be 100% real and functional — just against Open VSX, not the MS marketplace. Flagging this now so it's not a surprise in Phase 3.

---

## Phase 1 — Fork, build, rebrand skeleton
**Goal:** A window that launches, is legally and technically yours, and builds from source.

- Fork `microsoft/vscode`. Set up the Yarn + gulp build per their `HOWTOBUILD` — get it compiling and launching locally before touching anything.
- Rewrite `product.json`: `nameShort`/`nameLong` → **AutoPilot-ML**, applicationName, your own `dataFolderName` (so it doesn't collide with real VS Code user data), your own URL protocol handler, your own extensionsGallery block pointed at `open-vsx.org` (see Phase 3).
- Replace icons (Electron app icon, title-bar logo, welcome page) with the cube/robot mark from your brand identity.
- **Definition of done:** app launches under its own name, own icon, own data directory, `git log` shows it's your fork, and it's a completely separate install from any real VS Code / Cursor on the machine.

## Phase 2 — Verify the native shell works for real (Explorer / Outline / Timeline / Search)
**Goal:** Everything in Image 1 and Image 5 works exactly as VS Code ships it — no changes needed, just verification, because this is where "is it actually functional" gets decided.

- Open a real folder. Confirm Explorer lists real files.
- Open a Python file (matches your ML backend) — confirm Outline populates. This needs a real language server: bundle/install Pylance-equivalent (Open VSX has `ms-pyright`/`pylance`-alternatives — Pylance itself is MS-licensed and gallery-locked, so use `pyright` via Open VSX or ship it bundled).
- Make a file change and a commit — confirm Timeline shows real git history (built-in `git` + `git-base` extensions, already in Code-OSS).
- Confirm Search panel (Image 5) — case-sensitive/whole-word/regex toggles, files-to-include/exclude — all backed by the built-in ripgrep search, already real.
- **Definition of done:** for every empty-state message in your screenshots ("the active editor cannot provide outline information"), you can trigger the *populated* state with real data, not a placeholder.

## Phase 3 — Extensions Marketplace on Open VSX
**Goal:** Image 3, fully real: search, install counts, star ratings, install/uninstall.

- Point `product.json`'s `extensionsGallery` at Open VSX's service URLs (`https://open-vsx.org/vscode/gallery`, etc. — pin the exact fields from VSCodium's `product.json`, which does this correctly).
- Verify: search "Python", see real Microsoft-equivalent/community extensions, click Install, confirm it actually downloads and activates.
- Recreate the "Click to import all local Cursor/VS Code extensions" banner as a real feature: scan the user's existing VS Code `extensions/` folder and offer to copy/symlink them in.
- **Definition of done:** you can install a real extension (e.g. a Python linter) from your Marketplace panel and it actually lints your code.

## Phase 4 — Backend service layer (retire Gradio for this surface)
**Goal:** A real API your Electron frontend talks to. Your Gradio frontend was fine for a standalone demo of the 6-agent pipeline — it can't power an IDE panel, so this phase replaces it *for the IDE surface* (keep Gradio if you still want it as a separate dashboard).

- Stand up a FastAPI service exposing your six agents (PlannerAgent, DataEngineerAgent, MLEngineerAgent, EvaluationAgent, FrontendEngineerAgent, VerifierAgent) as endpoints, with a WebSocket or SSE stream for token-by-token agent output (this is what makes the chat panel feel real instead of a spinner-then-dump mock).
- Session/thread persistence: SQLite (or similar) per workspace, so chat history, the "history" clock icon, and the "+"/new-chat icon in the panel header (top-right of Images 1–7) are backed by real stored threads, not client-side state that vanishes on reload.
- Auth stub only if you actually need multi-user later — for a portfolio build, local single-user is fine; don't build billing/accounts unless "Upgrade to Pro" needs to be real.
- **Definition of done:** `curl`/Postman can hit the API directly and get a real streamed agent response, independent of the UI.

## Phase 5 — Agent panel shell (the actual new surface)
**Goal:** The right-hand panel in every screenshot — "New Agent" tab, chat input, header icons — as a real VS Code webview view, not an iframe pointing at a demo.

- Register a new View Container in the Activity Bar (or as a fixed secondary sidebar, matching your screenshots' right-side placement) with a webview-based view.
- Build the chat UI: input box with the "Plan, Build, / for skills, @ for context" placeholder, the tab bar (New Agent + "+" + history clock + "..." + split-view icon from the top-right of your screenshots).
- Wire the webview to Phase 4's WebSocket — every message sent actually invokes an agent and streams a real response into the panel.
- **Definition of done:** typing a real prompt and hitting enter produces a real, non-canned response from your backend, rendered incrementally.

## Phase 6 — Mode system (Agent / Plan / Debug / Multitask / Ask)
**Goal:** Image 6's dropdown, each option doing something genuinely different on your backend, not just relabeling the same call.

Suggested real mapping onto your six agents (adjust to your actual pipeline semantics):
- **Agent** → full orchestration run: PlannerAgent → DataEngineerAgent/MLEngineerAgent → EvaluationAgent → VerifierAgent, end to end.
- **Plan** → PlannerAgent only, returns a reviewable plan/artifact before any code executes.
- **Debug** → VerifierAgent (+ read access to recent run logs) focused on diagnosing a failure.
- **Multitask** → parallel dispatch: spin up more than one agent concurrently on independent sub-tasks (this is a real orchestration feature, not a UI label — needs your backend to support concurrent agent runs with separate result streams).
- **Ask** → read-only Q&A against the codebase/context, no file writes — routes to whichever agent(s) hold relevant context without invoking write actions.

- **Definition of done:** switching modes and sending the same prompt produces observably different backend behavior (different agent(s) invoked, different side effects).

## Phase 7 — Model/Composer selector
**Goal:** Image 7's "Composer 2.5 Fast" dropdown — a real registry of which model/agent-backend is active, not a static label.

- Backend exposes a `/models` endpoint listing what's actually available (your local models if AutoPilot-ML runs local-first, plus any API-backed options you choose to support).
- Selecting an entry changes which model/checkpoint the invoked agent actually uses for that turn.
- The lock icon in Image 1 vs. the open chevron in Image 7 suggests a gating state (e.g. locked until a workspace/project is loaded) — implement that as a real precondition check, not a cosmetic toggle.
- **Definition of done:** two different selections produce responses attributable to two different underlying models/checkpoints (verifiable via your backend logs).

## Phase 8 — Context system (@files, /skills, attach, mic)
**Goal:** The affordances in the input box are real, not decorative icons.

- `@` opens a picker over the real workspace file/symbol index (reuse VS Code's own workspace symbol provider rather than building a second one) and actually injects file contents into the agent's context.
- `/` opens a real skills registry — a list of callable capabilities/tools your agents expose (e.g. "run eval," "generate dataset") — selecting one actually invokes it.
- Paperclip/attach — real file upload into the agent context (images, CSVs for DataEngineerAgent, etc.).
- Mic — real speech-to-text (even a local Whisper-class model fits your local-first story) feeding the input box.
- **Definition of done:** `@some_file.py` in a prompt measurably changes the agent's response versus the same prompt without it.

## Phase 9 — Editor integration: diffs, accept/reject, checkpoints
**Goal:** When an agent proposes a code change, it shows as a real inline diff in the editor, and Accept/Reject actually writes/reverts the file — this is the single most important "not a demo" moment in the whole product.

- Agent write actions return structured file diffs; render them with Monaco's built-in diff editor.
- Accept → real filesystem write. Reject → discard, no write. Both need to survive app restart (i.e., not just an in-memory patch).
- Checkpoints: snapshot workspace state before each agent run (git stash/commit under the hood is the simplest real implementation) so "revert" is a real operation, matching the safety pattern Cursor/Antigravity both rely on.
- **Definition of done:** an agent-proposed change, once accepted, is visible in a fresh `git diff` outside the IDE.

## Phase 10 — Terminal & Run/Debug wired to agents
**Goal:** Image 2's "Run and Debug" entry and Code-OSS's built-in xterm.js terminal actually carry agent-executed commands.

- Let agents (e.g. DataEngineerAgent running a prep script, MLEngineerAgent kicking off training) execute through the real integrated terminal, with visible output — not a silent backend subprocess the user can't see.
- Wire Run/Debug to a real Debug Adapter Protocol config for at least Python, since your stack is ML/Python-heavy.
- **Definition of done:** you can watch, in the terminal pane, a command an agent decided to run and its real stdout/stderr.

## Phase 11 — Branding & theme pass
**Goal:** Apply your existing identity system now that the functional core is real — Orbitron/Azonix typography, dark background with electric cyan/violet accents, cube-robot mark on the welcome page and title bar, consistent with the Three.js hero page work already done.
- Title bar, activity bar icon set, Agent panel chrome, and the "Upgrade to Pro"-style CTA (if you keep a paid tier) all reskinned in one pass so nothing looks like default VS Code blue.
- **Definition of done:** side-by-side with your screenshots, only the icon/color language differs — the functional layout matches.

## Phase 12 — Verification matrix (run this against every screenshot)
| Screenshot element | Real backing behavior to verify |
|---|---|
| Outline (Image 1) | Populates from a real language server on a real file |
| Timeline (Image 1) | Shows real git commit history |
| Activity bar dropdown (Image 2) | Toggles real view visibility |
| Extensions list (Image 3) | Install button installs a real extension from Open VSX |
| Source Control panel (Image 4) | "Initialize Repository" runs real `git init`; "Publish to GitHub" performs a real OAuth + push |
| Search panel (Image 5) | Regex/include/exclude filters return real ripgrep results |
| Mode dropdown (Image 6) | Each mode invokes a distinguishable backend path |
| Model dropdown (Image 7) | Each model changes which backend/checkpoint answers |

## Phase 13 — Packaging & distribution
- `electron-builder` for Windows/macOS/Linux, matching your local-first philosophy (no forced cloud dependency for core editing).
- Auto-update channel.
- Local data (chat history, checkpoints) stored on-disk under your own `dataFolderName`, never silently phoned home.

---

## Running this plan inside Antigravity

- **One phase = one agent task**, not one giant prompt. Antigravity's context window degrades on very long single sessions — feeding it this whole document at once and saying "build all of it" is how you get exactly the mock-shell outcome you're trying to avoid.
- Use **Review Gates / Artifacts** after every phase — make the agent produce a screen recording or diff artifact proving the Definition of Done, before you approve moving on. This is the mechanism that keeps it honest about "functional vs. mock."
- Use the **Browser Subagent** in Phase 5 onward to visually diff the running app against these 7 screenshots directly — that's a much stronger check than describing the UI in words.
- Commit after every phase. If an agent goes down a wrong path in Phase 9 (the riskiest phase — real file writes), you want a one-command revert, not a manual cleanup.
- Phases 2, 3, and 10 depend on Phase 1's fork actually building — don't parallelize those until Phase 1 is confirmed done.

---

# PART B — The Full AI-Native Feature Set
### What actually makes something "a Cursor," not just a reskinned VS Code

Part A gets you a real, functional editor shell. This part is the layer that's genuinely hard and genuinely yours — every feature below is mapped to one of your six agents (PlannerAgent, DataEngineerAgent, MLEngineerAgent, EvaluationAgent, FrontendEngineerAgent, VerifierAgent). Adjust the mapping if it doesn't match your actual agent boundaries — this is a suggested wiring, not a fixed spec.

**Reality check first:** this list is the full commercial feature set of a mature product built by a well-funded team over ~2 years. Treat Tier 1 below as your actual MVP target. Tier 2/3 are what you layer on once Tier 1 is solid — don't try to build all 14 phases in parallel, and don't let Antigravity attempt them in one sweep.

## Priority tiers

**Tier 1 — without these it doesn't feel like Cursor at all:**
Phase 14 (Cursor Tab), Phase 15 (Inline Edit), Phase 16 (full @ context), Phase 17 (codebase indexing), Phase 18 (Rules), Phase 19 (multi-file diff review).

**Tier 2 — the differentiators, build once Tier 1 works end-to-end:**
Phase 20 (background agents), Phase 21 (terminal AI), Phase 22 (browser tool), Phase 23 (bug-finder).

**Tier 3 — polish, build last:**
Phase 24 (notepads), Phase 25 (import/onboarding), Phase 26 (usage dashboard), Phase 27 (privacy controls).

---

## Phase 14 — Cursor Tab (predictive inline completion)
**What Cursor actually does:** as you type, multi-line ghost-text suggestions appear, and — the actual differentiator over normal autocomplete — accepting one can jump your cursor to the *next* likely edit location elsewhere in the file, with another suggestion already queued.

- Implement as a VS Code `InlineCompletionItemProvider`, debounced on typing pauses.
- This can't route through your full agent orchestration chain — it needs sub-300ms latency, so it needs a dedicated fast-path inference endpoint, not the full planning pipeline.
- **Agent wiring:** MLEngineerAgent exposes a lightweight "next-edit" serving endpoint (small/fast local checkpoint), separate from its heavier training/build duties.
- **DoD:** typing in a real file produces multi-line suggestions under ~300ms, and accepting one can move the cursor to a second edit site with a fresh suggestion ready.

## Phase 15 — Inline Edit (Cmd+K / Ctrl+K)
**What:** select code, hit a shortcut, type an instruction, get a diff preview right there in the editor — no need to open the full chat panel.

- Use VS Code's inline-chat content-widget pattern; render the diff with Monaco's diff decorations directly on the selection.
- **Agent wiring:** routes through your Phase 6 "Agent" mode, scoped to just the selection instead of the whole file.
- **DoD:** select a function, ask for a refactor, see a real in-place diff decoration; accept applies it to the actual buffer.

## Phase 16 — Full @ Context System (expands Phase 8)
**What:** `@Files`, `@Folders`, `@Code` (symbol-level via LSP), `@Docs` (indexed external documentation), `@Web` (real search), `@Git` (diff/commit/PR data), `@Recent Changes`, `@Lint Errors` (live diagnostics feed).

- **Agent wiring:** DataEngineerAgent owns retrieval — this is literally its job. Each `@` symbol just changes what DataEngineerAgent pulls and injects before the request reaches whichever agent the Mode dropdown routes to.
- **DoD:** `@docs <library>` in a prompt produces a measurably different, citation-grounded response versus the same prompt without it.

## Phase 17 — Codebase Indexing (semantic search)
**What:** embeddings computed over the repo, chunked, with incremental re-indexing (content-hash diffed, not a full re-embed on every keystroke) so agents retrieve relevant code without needing the whole repo in context.

- Local embedding model + vector store (sqlite-vec/FAISS class) + file-watcher-driven incremental indexer — keeps your local-first story intact.
- **Agent wiring:** DataEngineerAgent runs this as a standing background job.
- **DoD:** edit one file, confirm only that file's embeddings recompute (check indexer logs); a semantic (non-exact-string) query returns the correct file.

## Phase 18 — Rules & Memories
**What:** project-level rules (checked into the repo, versioned) and user-level global rules — persistent instructions auto-injected into every agent call. Memories are longer-lived accumulated facts about the project/preferences across sessions.

- Rules = plain files the backend reads and prepends to every request.
- Memories = a small structured store PlannerAgent reads/writes across sessions.
- **Agent wiring:** PlannerAgent owns both.
- **DoD:** add a rule ("always write tests"), confirm the next agent call reflects it without re-stating it in the prompt.

## Phase 19 — Multi-file diff review UI (expands Phase 9)
**What:** when an agent run touches many files, you get a per-file diff list with individual or global accept/reject — Cursor's Composer review screen.

- **Agent wiring:** VerifierAgent computes the final diff set and holds writes pending explicit approval.
- **DoD:** a multi-file agent run can be partially accepted (say 2 of 5 files); the other 3 remain untouched on disk.

## Phase 20 — Background / Async Agents
**What:** dispatch a task to run asynchronously while you keep working, get notified with reviewable artifacts when done — same pattern as Antigravity's own Agent Manager.

- A real task queue backing Phase 6's "Multitask" mode, with a status list UI, so it doesn't block the chat panel.
- **Agent wiring:** any agent can run async; EvaluationAgent is a natural fit for "run the eval suite in the background."
- **DoD:** start a background task, close the panel, reopen later — progress/completion persisted, not tied to the panel staying open.

## Phase 21 — Terminal AI (Cmd+K in terminal)
**What:** natural language typed in the integrated terminal translates to a real shell command, shown before execution — user reviews/runs it.

- **Agent wiring:** MLEngineerAgent or a shared lightweight tool-agent; doesn't need full orchestration.
- **DoD:** "list python files modified in the last commit" produces a real, correct command in the actual terminal.

## Phase 22 — Browser tool (live testing)
**What:** agent spins up a real (headless) browser, interacts with the running app, takes screenshots/recordings as proof — the same mechanism Antigravity's Browser Subagent uses, and the same one you'll use in Phase 12 to verify your own build against these screenshots.

- Playwright-driven, screenshots/recordings returned as artifacts in the chat panel.
- **Agent wiring:** FrontendEngineerAgent.
- **DoD:** ask it to "test the login form," get back a real screenshot sequence of it actually doing so — not a text description.

## Phase 23 — Bug-finder / pre-commit review
**What:** before a commit, an agent scans the diff for likely bugs and flags them.

- **Agent wiring:** EvaluationAgent, triggered as a real pre-commit hook off the Source Control panel's commit action.
- **DoD:** introduce a real bug, attempt to commit, get a flag referencing the actual line.

## Phase 24 — Notepads
**What:** reusable, `@`-referenceable saved prompts/context templates.

- Markdown files in a notepads folder, indexed like Rules, selectable from the `@` picker.
- **DoD:** create one, `@`-reference it, confirm its content is verifiably pulled into the prompt.

## Phase 25 — Settings/Extensions import & onboarding
**What:** extends Phase 3's "import local extensions" banner to also import `keybindings.json`, `settings.json`, and snippets from an existing VS Code/Cursor install.

- **DoD:** fresh install → run import → real settings appear, not placeholders.

## Phase 26 — Usage dashboard & plan tiers
**Build only if AutoPilot-ML is meant to be a real product with paid tiers.** Otherwise, remove the "Upgrade to Pro" affordance entirely rather than leaving a non-functional button — a fake billing CTA is exactly the kind of mock element the rest of this plan is designed to avoid.

- **DoD:** either wired to a real usage/billing backend, or absent from the UI.

## Phase 27 — Privacy & data controls
**What:** a toggle guaranteeing no code leaves the machine — likely your *default*, not an add-on, given AutoPilot-ML's local-first positioning.

- **DoD:** with the toggle on, verify via network monitoring that no outbound calls occur.

---

## Revised full build order

1. Phases 1–3 (fork, shell, marketplace) — foundation
2. Phase 4 (backend service layer) — before any AI feature can be real
3. Phases 5–9 (agent panel, modes, model selector, basic context, single-file diff) — MVP chat/agent loop
4. **Tier 1 of Part B (14–19)** — this is the point where it starts feeling like Cursor
5. Phases 10–11 (terminal/debug wiring, branding pass)
6. **Tier 2 of Part B (20–23)** — differentiators
7. Phase 12 (verification matrix) — re-run after every tier, not just once at the end
8. **Tier 3 of Part B (24–27)** — polish
9. Phase 13 (packaging/distribution)

---

# PART C — Beginner path: exact steps and prompts for Antigravity

You don't need to know how to code to run this — you need to know how to (1) do the one-time setup below, (2) paste a prompt, (3) look at what comes back and say yes or no. That's the whole loop, repeated 27 times.

## One-time setup (before you open Antigravity at all)

1. **Install Git** if you don't have it (git-scm.com) and **create a free GitHub account** if you don't have one.
2. **Fork the base editor:** go to `github.com/microsoft/vscode`, click **Fork** (top right). This creates your own copy at `github.com/<your-username>/vscode`.
3. **Install Google Antigravity** from `antigravity.google`, sign in with your Google account. Free tier is fine to start.
4. **Clone your fork locally.** Open a terminal and run:
   ```
   git clone https://github.com/<your-username>/vscode.git autopilot-ml
   cd autopilot-ml
   ```
5. **Open that folder in Antigravity** (File → Open Folder), same as you would in VS Code.
6. **Know the two surfaces:** Antigravity has an **Editor View** (hands-on coding, like normal VS Code) and a **Manager Surface** (you assign a task, an agent works semi-independently, then hands you an Artifact to review). **Use the Manager Surface for this entire plan** — it's built around that review loop.
7. **Locate your existing agent backend.** You already have PlannerAgent/DataEngineerAgent/MLEngineerAgent/EvaluationAgent/FrontendEngineerAgent/VerifierAgent code somewhere. Open that project as a second folder in the same Antigravity workspace (or note its full file path) — several prompts below tell the agent to go read it before wiring anything up.

## The loop, every phase

1. Start a **new task** on the Manager Surface.
2. Paste that phase's prompt block exactly as written.
3. Let it work. It will come back with an **Artifact** — a summary, diffs, and often a screenshot or recording.
4. Check it against that phase's "✅ check" line below.
5. Matches → reply **"Approved, commit this."** Doesn't match → describe exactly what's wrong directly on the artifact (don't start a new task) and let it fix it in place.
6. Only start the next phase once the current one is committed. Don't run phases in parallel until you're comfortable — sequential is safer while you're learning what "done" looks like.

---

### Phase 1 — Fork, build, rebrand skeleton
```
I've opened a fresh fork of microsoft/vscode in this workspace. Turn it into my own
product, "AutoPilot-ML":

1. Get the project building and launching locally, following the repo's own
   HOWTOBUILD/CONTRIBUTING instructions.
2. In product.json: set nameShort/nameLong to "AutoPilot-ML", set a unique
   applicationName and dataFolderName (must NOT be "Code" or match any existing
   VS Code/Cursor install on this machine), and set a unique URL protocol handler.
3. Swap the app icon and title-bar logo for a placeholder cube icon for now —
   just confirm the icon system is wired and swappable, final art comes later.
4. Confirm it launches under the new name with its own separate user-data folder.
5. Commit as one clean commit.

Give me a screen recording proving it launches with the new name/icon before
you finish.
```
✅ Check: a window opens titled "AutoPilot-ML," not "Code," and it's clearly separate from any other editor on your machine.

### Phase 2 — Verify the native shell (Explorer/Outline/Timeline/Search)
```
Using the AutoPilot-ML app we just built, verify — don't rebuild, just verify and
fix if broken — that these stock VS Code features actually work with real data:

1. Open this repo as a workspace. Confirm Explorer lists real files.
2. Open any .py file. Confirm the Outline panel populates from a real language
   server. If it doesn't, install/bundle pyright so Python outline works.
3. Make a small file edit and commit it. Confirm the Timeline panel shows that
   real commit.
4. Open the Search panel, search a real term across files, confirm the
   case-sensitive/whole-word/regex toggles and files-to-include/exclude fields
   all work against real ripgrep results.

Give me a recording of each of these four things actually working, not just
the empty-state screens.
```
✅ Check: Outline shows real functions/classes, Timeline shows your real commit, Search returns real matches — none of the four say "cannot provide information."

### Phase 3 — Extensions Marketplace on Open VSX
```
Point this app's Extensions Marketplace at the Open VSX registry (open-vsx.org)
instead of Microsoft's marketplace — Microsoft's ToS forbids non-Microsoft
products from using theirs, this is what Cursor/Windsurf/VSCodium all do
instead.

1. Update product.json's extensionsGallery fields to Open VSX's service URLs
   (use VSCodium's product.json as the reference for the exact field values).
2. Verify: search "Python" in the Extensions panel, confirm real results with
   real install counts/ratings appear.
3. Install one real extension through the panel and confirm it actually
   activates (e.g. install a linter, open a file with a lint error, confirm
   the error is flagged).
4. Add a banner offering to import extensions from any existing VS Code
   install found on this machine, and make that import actually work.

Show me the real extension you installed actually doing something (e.g. the
lint error appearing).
```
✅ Check: you can search, install, and use a real extension — not just see it listed.

### Phase 4 — Backend service layer (retire Gradio for this surface)
```
I have an existing multi-agent Python backend at [PASTE YOUR BACKEND'S FOLDER
PATH HERE] with six agents: PlannerAgent, DataEngineerAgent, MLEngineerAgent,
EvaluationAgent, FrontendEngineerAgent, VerifierAgent. It currently has a
Gradio frontend — leave that alone, we're adding a new interface for it, not
replacing the existing one.

1. Read that backend code so you understand how each agent is currently
   invoked (function signatures, inputs/outputs).
2. Build a new FastAPI service in front of it exposing each agent as an
   endpoint, plus a WebSocket (or SSE) endpoint that streams an agent's
   output token-by-token instead of waiting for the full response.
3. Add a SQLite store for chat threads: each thread has an id, a list of
   messages, and timestamps, so history survives a restart.
4. Write a short README in this new service's folder explaining how to run
   it and listing every endpoint.

Prove it works by showing me a real curl/Postman call to one agent's endpoint
returning a real streamed response — not a mock/stub response.
```
✅ Check: you (or the agent, showing you) can call the API directly, outside any UI, and get a real answer from one of your actual agents.

### Phase 5 — Agent panel shell
```
In the AutoPilot-ML editor, add a new panel in the right-hand sidebar (a View
Container with a webview view) that matches this layout: a tab bar with
"New Agent" + a "+" button + a history icon + a "..." menu + a split-view
icon, and below it a chat input box with placeholder text
"Plan, Build, / for skills, @ for context".

Wire this webview to the WebSocket endpoint from Phase 4. Sending a message
in the input box must call the real backend and stream the real response
into the panel — no placeholder/canned responses anywhere in this phase.

Show me a real prompt sent from this panel producing a real streamed
response from one of the six agents.
```
✅ Check: type something real, watch a real answer stream in — not instantly appear, not the same canned text every time.

### Phase 6 — Mode system (Agent / Plan / Debug / Multitask / Ask)
```
Add a mode dropdown above the chat input (Agent / Plan / Debug / Multitask /
Ask, matching this exact list and order), and wire each mode to a genuinely
different backend behavior:

- Agent: full run — PlannerAgent, then DataEngineerAgent/MLEngineerAgent,
  then EvaluationAgent, then VerifierAgent, in sequence.
- Plan: PlannerAgent only, returns a plan for review, does not touch files.
- Debug: VerifierAgent only, focused on diagnosing a described failure.
- Multitask: dispatch two or more agents concurrently on independent parts
  of the same request, with separate result streams.
- Ask: read-only — answers from context, invokes no agent that writes files.

Send the same prompt in Agent mode and Ask mode and show me the two
different backend call traces to prove they actually diverge.
```
✅ Check: switching modes visibly changes what happens on the backend, not just a UI label.

### Phase 7 — Model/backend selector
```
Add a model/backend selector dropdown next to the mode dropdown. Have the
backend expose a /models endpoint listing whichever real model(s)/checkpoints
your agents can actually use (local models first, matching this product's
local-first design). Selecting an entry in the UI must change which
model/checkpoint actually answers the next request.

Prove it: run the same prompt against two different selected models and
show me two responses you can attribute to two different backends via your
server logs.
```
✅ Check: two different selections genuinely produce two different backends answering, verifiable in logs.

### Phase 8 — Context system (@files, /skills, attach, mic)
```
Make the chat input's affordances real:

1. "@" opens a picker over this workspace's real files and symbols (reuse
   VS Code's own workspace symbol provider) and actually inserts the
   referenced file/symbol content into the request sent to the backend.
2. "/" opens a picker listing real callable capabilities your agents expose
   (e.g. "run eval," "generate dataset") — selecting one actually invokes it.
3. The paperclip icon lets you attach a real file, which is actually sent to
   the backend as context.
4. The mic icon does real speech-to-text into the input box (a local
   Whisper-class model is fine, keeps this local-first).

Prove @-context works: send the same prompt with and without "@somefile.py"
and show me the two different responses.
```
✅ Check: referencing a file with @ measurably changes the answer versus not referencing it.

### Phase 9 — Editor integration: diffs, accept/reject, checkpoints
```
When an agent proposes a code change, render it as a real inline diff in the
editor using Monaco's diff editor — not a text description of the change.

1. Add Accept/Reject controls on the diff. Accept must actually write the
   file to disk. Reject must leave the file untouched.
2. Before each agent run that will write files, create a checkpoint (a real
   git stash or commit under the hood) so I can revert to before that run.

Prove it: have an agent propose a change, reject it, confirm the file is
unchanged; run it again, accept it, confirm `git diff` outside the app shows
the real change.
```
✅ Check: rejected changes leave zero trace on disk; accepted changes are visible in real git diff.

### Phase 10 — Terminal & Run/Debug wired to agents
```
Let agents execute real commands through this app's built-in integrated
terminal (visible to me, not a hidden subprocess) — e.g. DataEngineerAgent
running a data-prep script. Also wire the Run and Debug panel to a real
Debug Adapter Protocol config for Python.

Prove it: ask an agent to run a real script and show me its actual output
appearing in the visible terminal pane.
```
✅ Check: you can watch, in the terminal, a command the agent decided to run and its real output.

### Phase 11 — Branding & theme pass
```
Apply this visual identity across the whole app: Orbitron/Azonix typography,
dark background, electric cyan and violet accent colors, and the cube/robot
mark on the title bar and welcome page. Implement this as a CSS
custom-properties/design-token layer, not hardcoded values scattered through
the workbench code, so a future re-theme is a token swap, not a rewrite.

Show me screenshots of the title bar, activity bar, and agent panel with the
new theme applied.
```
✅ Check: consistent color/typography everywhere, and you're told it's token-based (ask it to point you to the token file).

### Phase 12 — Verification matrix (re-run after every tier)
```
Go through this checklist against the actual running app and report
pass/fail with evidence (screenshot or recording) for each:

- Outline populates from a real language server
- Timeline shows real git history
- Extensions panel installs a real extension from Open VSX
- Source Control "Initialize Repository" runs real git init
- Source Control "Publish to GitHub" performs a real push
- Search panel returns real ripgrep results with working filters
- Each chat Mode invokes a distinguishable backend path
- Each Model selection is attributable to a different backend/checkpoint

Do not mark anything "pass" without attached evidence.
```
✅ Check: every row has real evidence attached, not just a checkmark.

### Phase 13 — Packaging & distribution
```
Package this app for distribution using electron-builder, for Windows,
macOS, and Linux, as a FULLY SELF-CONTAINED offline installer (not a
web-installer stub that downloads components during install):

1. Bundle all local model weights (Cursor Tab model, embedding model, mic
   speech-to-text model) directly inside the installer — do not fetch them
   on first run.
2. Freeze the Python backend's dependencies into a portable environment or
   standalone executable (e.g. via PyInstaller) bundled alongside the
   Electron app — the end user must not need pip or internet access to run
   the backend.
3. Retain the original MIT license/copyright notice from microsoft/vscode
   somewhere in the distribution (a LICENSE or NOTICE file is sufficient).
4. Confirm all local data (chat history, checkpoints) is stored under this
   app's own data folder from Phase 1, and confirm no data leaves the
   machine without an explicit user action.
5. Auto-update is fine to include but must be optional/skippable — the app
   must fully function with it disabled and no network present.

Install this on a machine with no internet connection and confirm the core
editing + local agent chat loop works end to end. Give me the built
installers plus a short doc explaining what's bundled vs. what still
requires internet (extensions marketplace, @Web/@Docs, Publish to GitHub,
auto-update).
```
✅ Check: it actually launches and the core agent chat works with the network disabled — and you get a written list of exactly which features still need internet.

---

### Phase 14 — Cursor Tab (predictive inline completion)
```
Add predictive multi-line inline completion (VS Code's
InlineCompletionItemProvider API) backed by a new fast-path endpoint on
MLEngineerAgent — this must be a separate lightweight endpoint from the
full agent pipeline, since it needs to respond in under ~300ms as I type.
Debounce on typing pauses. When I accept a suggestion, if there's another
likely edit location elsewhere in the file, jump my cursor there with a
fresh suggestion ready (matches Cursor's "next edit" behavior).

Show me a recording of you typing in a real file and getting multi-line
ghost-text suggestions with real latency measured.
```
✅ Check: suggestions appear fast (not a multi-second wait) and span more than one line.

### Phase 15 — Inline Edit (Cmd+K)
```
Add an inline-edit command: select code, press Cmd+K (Ctrl+K on
Windows/Linux), type an instruction in a small widget that appears at the
selection, and get a diff preview rendered directly in the editor via
Monaco's diff decorations — without opening the full chat panel. Route the
request through Agent mode from Phase 6, scoped to just the selection.

Show me selecting a real function, asking for a refactor, and the real diff
appearing inline; accepting it must change the actual file.
```
✅ Check: you never had to open the sidebar panel — the whole interaction happens at the selection.

### Phase 16 — Full @ context system
```
Extend the "@" picker from Phase 8 to support: @Files, @Folders, @Code
(symbol-level via the language server), @Docs (crawl and index a doc site I
give you), @Web (a real web search call), @Git (real diff/commit/PR data
from this repo), @Recent Changes, and @Lint Errors (live diagnostics).
DataEngineerAgent should own retrieval for all of these — each @ symbol just
changes what it fetches before the request reaches whichever agent Mode
routes to.

Prove @Docs works: give me a doc site URL, then show me a response that
cites content actually pulled from it.
```
✅ Check: at least @Files, @Code, and @Docs are demonstrably real, not stubbed.

### Phase 17 — Codebase indexing (semantic search)
```
Have DataEngineerAgent run a standing background indexing job over this
workspace: chunk files, compute embeddings with a local embedding model,
store them in a local vector store, and re-index incrementally by content
hash (only changed files get re-embedded, not the whole repo every time).

Prove it: edit one file, show me the indexer log confirming only that file
was re-embedded; then run a semantic search for a concept (not an exact
string) and show me it returning the right file.
```
✅ Check: incremental re-indexing is proven in logs, and semantic search actually works on meaning, not just string match.

### Phase 18 — Rules & Memories
```
Add support for project-level rules: a folder of plain text/markdown files
in this repo that PlannerAgent reads and prepends to every request. Add a
small structured store for cross-session memories PlannerAgent can read and
write to (facts/preferences that persist between chat sessions, not just
within one).

Prove it: add a rule like "always write a test for new functions," send a
prompt that would normally not include a test, and show me the response
honoring the rule without me repeating it.
```
✅ Check: the rule visibly changes behavior without being restated in the prompt.

### Phase 19 — Multi-file diff review UI
```
Extend the Phase 9 diff view to handle multi-file agent runs: show a list of
every touched file with its own diff, and let me accept or reject files
individually or all at once, before anything is written to disk.

Prove it: trigger an agent run that touches at least 3 files, accept only
one of them, and show me via git diff that only that one file actually
changed on disk.
```
✅ Check: partial accept genuinely results in partial writes.

### Phase 20 — Background/async agents
```
Build a real task queue so Multitask mode (Phase 6) can run agents
concurrently in the background without blocking the chat panel. Add a
status list UI showing running/queued/completed background tasks.

Prove it: start a background task, close the agent panel, reopen it later,
and show me the task's progress/result persisted — not lost when the panel
closed.
```
✅ Check: closing and reopening the panel doesn't lose in-progress work.

### Phase 21 — Terminal AI (Cmd+K in terminal)
```
In the integrated terminal, add a trigger (e.g. Cmd+K while terminal is
focused) that lets me type a natural-language request, sends it to a
lightweight agent endpoint, and inserts a real generated shell command into
the terminal for me to review before running — it must not auto-execute.

Prove it: type "list python files changed in the last commit" and show me
the real, correct command it inserts.
```
✅ Check: the generated command is correct and requires my manual Enter to run.

### Phase 22 — Browser tool (live testing)
```
Give FrontendEngineerAgent a real browser-automation tool (Playwright,
headless Chrome) it can call to interact with a running app — click
buttons, fill forms, take screenshots — and return those screenshots/
recordings as artifacts in the chat panel.

Prove it: ask it to "test the login form" on a real running instance of
something in this workspace and show me the real screenshot sequence of it
doing so.
```
✅ Check: you get real screenshots of real interaction, not a written description.

### Phase 23 — Bug-finder / pre-commit review
```
Hook EvaluationAgent into the Source Control panel's commit action as a
real pre-commit check: before a commit completes, it scans the diff and
flags likely bugs with the specific line referenced.

Prove it: introduce a real bug (e.g. an off-by-one error), attempt to
commit, and show me the real flag referencing that exact line.
```
✅ Check: the flag references a real line number in a real bug you introduced.

### Phase 24 — Notepads
```
Add "notepads": markdown files in a dedicated folder holding reusable
prompt/context snippets, indexed the same way as Rules, selectable from the
"@" picker.

Prove it: create one, reference it with @ in a prompt, and show me its
content actually reaching the backend request.
```
✅ Check: the notepad's content is verifiably included, not just referenced by name.

### Phase 25 — Settings/extensions import & onboarding
```
Extend the Phase 3 import banner to also import keybindings.json,
settings.json, and snippets from any existing VS Code/Cursor install found
on this machine.

Prove it: run the import on a machine with an existing VS Code install and
show me real settings values now present in AutoPilot-ML.
```
✅ Check: real values transferred, not just a "success" message.

### Phase 26 — Usage dashboard & plan tiers (only if you're monetizing)
```
If I have a real billing/usage backend, wire the "Upgrade to Pro" button and
a usage dashboard to it. If I don't have one yet, remove the "Upgrade to
Pro" button and any usage-limit UI entirely rather than leaving it
non-functional.

Tell me clearly which path you took and why.
```
✅ Check: no dead/fake buttons remain in the UI either way.

### Phase 27 — Privacy & data controls
```
Add a privacy toggle that, when enabled, guarantees no code or prompt data
leaves this machine — default it to ON, matching this product's local-first
positioning. Document exactly which network calls are disabled by the
toggle.

Prove it: with the toggle on, use a network monitor and show me that no
outbound calls occur during a normal agent interaction.
```
✅ Check: you're shown actual proof (network monitor output) of zero outbound calls, not just a description.
