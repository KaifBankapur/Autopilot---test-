# IDE Feature Implementation Plan

> Implement all features from `IDE_FEATURES_SPEC.md` into our existing AutoPilot-ML IDE.
> **Rule: Keep all existing fonts & colors untouched. Only add new features and behavior.**

## Scope Analysis

### Already Built ✅
- Top Menu Bar with dropdowns (File, Edit, Selection, View, Go, Run, Terminal, Help)
- Activity Bar (Explorer, Search, Settings)
- Explorer sidebar with file tree (New File, New Folder, Refresh)
- Monaco Editor with syntax highlighting
- AI Chat sidebar (right panel)
- Cmd+K inline editor
- Theme engine (Dark, Light, Modern)
- Settings modal
- GSAP animations
- WebSocket build pipeline with ghost typing

### Missing Features (Grouped by Priority)

---

## Phase 1: Status Bar + Bottom Panel (High Impact, Foundation)

### [NEW] Status Bar
Add a thin bar at the very bottom of the IDE showing:
- Left: Branch indicator, error/warning count
- Right: Cursor Ln/Col, Indentation, Encoding, Language Mode, AI Model selector

#### [MODIFY] [index.html](file:///f:/autopilot%20anigravity%20by%20repo/AutoPilot-ML/ide/index.html) ✅ Complete
- Added `<div class="status-bar">` with left and right sections before closing `</div>` of ide-container.

#### [MODIFY] [style.css](file:///f:/autopilot%20anigravity%20by%20repo/AutoPilot-ML/ide/style.css) ✅ Complete
- Added `.status-bar` styles (22px height, flex, existing color variables).

#### [MODIFY] [app.js](file:///f:/autopilot%20anigravity%20by%20repo/AutoPilot-ML/ide/app.js) ✅ Complete
- Listen to Monaco `onDidChangeCursorPosition` to update Ln/Col in real-time.
- Listen to Monaco `onDidChangeModelLanguage` to update Language Mode.

### [NEW] Bottom Panel (Terminal/Problems/Output)
Add a resizable bottom panel with tabs for Terminal, Problems, and Output.

#### [MODIFY] [index.html](file:///f:/autopilot%20anigravity%20by%20repo/AutoPilot-ML/ide/index.html) ✅ Complete
- Added `<div class="bottom-panel">` between editor area and status bar with tab strip + content areas.

#### [MODIFY] [style.css](file:///f:/autopilot%20anigravity%20by%20repo/AutoPilot-ML/ide/style.css) ✅ Complete
- Added `.bottom-panel` styles with resize handle, tab switching.

#### [MODIFY] [app.js](file:///f:/autopilot%20anigravity%20by%20repo/AutoPilot-ML/ide/app.js) ✅ Complete
- Panel toggle with Ctrl+J, drag-to-resize, tab switching logic.

---

## Phase 2: Enhanced Editor Features (Core IDE Feel) ✅ Complete

### Editor Tab System ✅
- Multiple tabs (not just one "code" tab)
- Close button (×) on each tab with unsaved dot (●)
- Middle-click to close
- Tab context menu (right-click)

### Monaco Editor Enhancements ✅
- Enable minimap
- Enable breadcrumbs bar
- Enable bracket pair colorization
- Enable sticky scroll
- Enable code folding indicators
- Go to Line (Ctrl+G) dialog
- Find & Replace widget (already built-in to Monaco, just enable keybindings)

### Editor Area Split ✅
- Drag tab to right edge to split editor side-by-side

---

## Phase 3: Explorer Enhancements (Professional File Tree) ✅ Complete

### Context Menu (Right-Click) ✅
- Rename (inline editing), Delete, Copy Path, Copy Relative Path
- Open in Terminal

### File Tree Improvements ✅
- Collapsible folders with chevron rotation animation
- Drag & drop files between folders
- "Open Editors" section above the file tree
- "Outline" section below the file tree showing symbols from Monaco

### More File Icons ✅
- `.js`, `.ts`, `.jsx`, `.tsx`, `.json`, `.md`, `.yml`, `.css`, `.env`, `Dockerfile`, `.gitignore`, etc.

---

## Phase 4: Command Palette & Quick Open (Navigation) ✅ Complete

### Command Palette (Ctrl+Shift+P) ✅
- Fuzzy-search overlay listing all IDE commands
- Recently used commands at top
- Execute on Enter

### Quick Open (Ctrl+P) ✅
- Fuzzy file search across the project tree
- Preview on arrow key navigation

### Go to Line (Ctrl+G) ✅
- Small input overlay to jump to a line number

---

## Phase 5: AI Chat Enhancements (Cursor Parity) ✅ Complete

### @-Mentions ✅
- Typing `@` in the chat input opens a dropdown to tag files/folders

### Apply Flow (Diff View) ✅
- When AI generates code, show a diff view (red/green) instead of instant replace
- Accept/Reject buttons

### Chat History ✅
- `+` button to start a new chat
- History icon to see past conversations

---

## Phase 6: Source Control & Extensions (Activity Bar) ✅ Complete

### Source Control View (Git) ✅
- Commit message input, changed files list with M/U/D indicators
- Stage/unstage buttons

### Extensions View ✅
- Search field, installed list, recommended list

### Debug View ✅
- Breakpoints list, call stack, variable inspector

---

## Execution Strategy

I will implement these in phases, shipping each phase as a working increment. Each phase modifies the same three files:
1. `ide/index.html` — DOM structure
2. `ide/style.css` — Visual styles
3. `ide/app.js` — Interactive logic

## Verification Plan

### Manual Verification
After each phase:
1. Refresh browser at `http://localhost:8000/ide/`
2. Test every new interactive element
3. Verify no regressions in existing features

> [!IMPORTANT]
> This is a large multi-phase effort. I recommend starting with **Phase 1 (Status Bar + Bottom Panel)** and **Phase 2 (Editor Enhancements)** first, as they deliver the biggest visual impact. Shall I proceed?
