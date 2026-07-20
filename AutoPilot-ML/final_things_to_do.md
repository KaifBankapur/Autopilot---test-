# AutoPilot-ML: Final Implementation & Stabilization Checklist

Based on a comprehensive architectural review of the `AutoPilot-ML` codebase (FastAPI backend, LangGraph state machine, and VS Code Electron fork), the following critical action items must be completed before packaging the final production build (Phase 13). 

These tasks address silent failures, connection stability, and AI context leaking, moving the project from a "working prototype" to a stable, Cursor-parity IDE.

## Priority 1: Frontend Diff Extraction & "Cmd+K" Fixes
Currently, the LLM output streams raw markdown directly into the UI. To prevent corrupting user files with conversational filler, the frontend must intercept code blocks and cleanly apply them.

- [x] **Implement Markdown Parser in `chat.js`**: Update the WebSocket `onmessage` handler to detect ` ``` ` blocks in the incoming `LLM_STREAM`.
- [x] **Render "Apply" Buttons**: Instead of just rendering code as HTML text, render a clickable "Apply" button inside the webview for each code block.
- [x] **Wire `applyDiff` Messaging**: When the "Apply" button is clicked, strip the markdown backticks and send a `vscode.postMessage({ type: 'applyDiff', newLines: extractedCodeArray })` to the extension host.
- [x] **Validate `diffManager.ts`**: Ensure the diff engine cleanly inserts the extracted array without trailing markdown syntax.

## Priority 2: LangGraph State & Checkpointer Stability (Backend)
The `SharedState` object currently mutates the `messages` list in-place. While this works in memory, it will corrupt LangGraph's SQLite checkpointing and break time-travel debugging.

- [x] **Refactor `SharedState` Reducers**: In `shared_state.py`, import `Annotated` and `add` from `operator` (or `langgraph`), and update the messages field: `messages: Annotated[List[AgentMessage], add] = Field(...)`.
- [x] **Update Node Returns**: Refactor nodes in `workflow_v2.py` (like `chat_node`, `edit_node`, etc.) to return `{"messages": [new_message]}` instead of mutating `state.messages` in-place and returning the entire list.
- [x] **Verify SQLite Checkpointer**: Run a multi-step workflow with the `SqliteSaver` enabled and confirm that state diffs are saved correctly without duplicating the conversation history.

## Priority 3: WebSocket Resiliency (Extension UI)
The current extension relies on a hardcoded 3-second reconnect loop. If the backend is down, this will spam the local network and burn CPU.

- [x] **Implement Exponential Back-off**: In `chat.js`, replace the fixed `setTimeout` with a jittered exponential back-off function (e.g., 1s, 2s, 4s, 8s, up to a max of 30s).
- [x] **Add UI Connection Status**: Add a visual indicator (e.g., a colored dot or banner) in the webview to show when the WebSocket is "Connected", "Disconnected", or "Reconnecting...".
- [x] **Handle Missed Messages**: Ensure that if a reconnect happens mid-stream, the UI handles the state gracefully without crashing.

## Priority 4: Clean up FastAPI Tech Debt
The backend is currently trying to serve a legacy static web app, which conflicts with the native Electron IDE architecture.

- [x] **Remove Static Mounts**: In `api/main.py`, remove the `app.mount("/", StaticFiles(directory="ide", html=True))` logic.
- [x] **Remove Ghost Directories**: Remove `os.makedirs("ide", exist_ok=True)` to prevent the creation of unused folders.
- [x] **Restrict API Surface**: Ensure the FastAPI server acts *strictly* as a REST/WebSocket API provider for the Electron extension, closing any unnecessary HTTP rendering routes.

## Priority 5: Stabilize the Native Build Pipeline (DevOps)
Building a VS Code fork natively on Windows is highly volatile due to `node-gyp` and C++ dependencies (as seen in the `compile-client` exit errors).

- [x] **Migrate Build Environment**: Set up a `.devcontainer.json` or run the build commands strictly inside WSL2 (Ubuntu).
- [x] **Configure `electron-builder`**: Ensure the build script uses `electron-builder --win` from within the Linux/WSL environment to cross-compile the Windows `.exe` installer.
- [x] **Verify Open-VSX**: Double-check `product.json` in the `autopilot-ide` directory to absolutely guarantee it points to `open-vsx.org` and not Microsoft's proprietary marketplace.
