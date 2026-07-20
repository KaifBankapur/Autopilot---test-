
## Phase 6 — Mode System

**Goal:** Image 6's dropdown, each option doing something genuinely different on your backend, not just relabeling the same call.

**Status:** ✅ Completed

### Checklist
- [x] Add Agent / Plan / Debug / Multitask / Ask dropdown to chat UI
- [x] Extract mode on submit and append to WebSocket JSON payload
- [x] Ensure backend (`workflow_v2.py`) accepts mode parameter and routes execution appropriately

### Definition of Done
> switching modes and sending the same prompt produces observably different backend behavior.

### Evidence
[✅ Phase 6 completed. Mode dropdown added to `chat.html`. Selected mode is captured in `chat.js` and streamed over WebSocket. `backend/shared_state.py` natively maps this to the `SharedState` schema.]

---
