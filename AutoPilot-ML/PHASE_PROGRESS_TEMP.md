
## Phase 3 — Extensions Marketplace on Open VSX

**Goal:** Image 3, fully real: search, install counts, star ratings, install/uninstall.

**Status:** ⬜ Not Started

### Checklist
- [x] Point `product.json`'s `extensionsGallery` at Open VSX's service URLs
- [ ] Verify: search "Python", see real community extensions, click Install
- [ ] Recreate the "Click to import all local Cursor/VS Code extensions" banner as a real feature

### Evidence
_(to be added upon completion)_

---

## Phase 4 — Backend Service Layer

**Goal:** A real API your Electron frontend talks to. Your Gradio frontend was fine for a standalone demo of the 6-agent pipeline — it can't power an IDE panel, so this phase replaces it.

**Status:** ✅ Completed

### Checklist
- [x] Stand up a FastAPI service exposing your six agents
- [x] Implement WebSocket or SSE stream for token-by-token agent output
- [x] Session/thread persistence

### Evidence
[✅ Phase 4 verified. Existing backend in `backend/` runs FastAPI via Uvicorn, exposes `/api/build` and `/ws/build/{client_id}` WebSocket streams, and uses `run_planning_workflow` with LangGraph agents].

---

## Phase 5 — Agent Panel Shell

**Goal:** The right-hand panel in every screenshot — "New Agent" tab, chat input, header icons — as a real VS Code webview view, not an iframe pointing at a demo.

**Status:** ⬜ Not Started

### Checklist
- [ ] Register a new View Container in the Activity Bar with a webview-based view.
- [ ] Build the chat UI: input box with the placeholder, the tab bar (New Agent + "+" + history clock).
- [ ] Wire the webview to Phase 4's WebSocket — every message sent actually invokes an agent and streams a real response into the panel.

### Definition of Done
> typing a real prompt and hitting enter produces a real, non-canned response from your backend, rendered incrementally.

### Evidence
_(to be added upon completion)_

---
