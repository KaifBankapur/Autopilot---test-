# AutoPilot-ML IDE — Complete Feature Specification

> Every single pixel, click, scroll, hover, animation, keyboard shortcut, and interaction
> documented for building a production-grade AI Code Editor.

---

## TABLE OF CONTENTS

1. [Window Chrome & Title Bar](#1-window-chrome--title-bar)
2. [Top Menu Bar](#2-top-menu-bar)
3. [Activity Bar (Far-Left Icon Strip)](#3-activity-bar-far-left-icon-strip)
4. [Primary Sidebar (Left Panel)](#4-primary-sidebar-left-panel)
5. [Editor Area (Central Region)](#5-editor-area-central-region)
6. [Bottom Panel (Terminal / Output / Problems)](#6-bottom-panel-terminal--output--problems)
7. [Status Bar (Bottom Edge)](#7-status-bar-bottom-edge)
8. [AI Chat Sidebar (Right Panel)](#8-ai-chat-sidebar-right-panel)
9. [Command Palette & Quick Open](#9-command-palette--quick-open)
10. [Inline AI Features (Cmd+K / Ghost Text)](#10-inline-ai-features-cmdk--ghost-text)
11. [Composer / Agent Mode](#11-composer--agent-mode)
12. [Settings & Preferences](#12-settings--preferences)
13. [Keyboard Shortcuts Reference](#13-keyboard-shortcuts-reference)
14. [Animations & Micro-Interactions](#14-animations--micro-interactions)
15. [Theming System](#15-theming-system)

---

## 1. WINDOW CHROME & TITLE BAR

### 1.1 Desktop (Electron) Title Bar
- `[ ]` **Custom Title Bar:** Replace native OS title bar with a custom dark bar matching the IDE theme.
- `[ ]` **Window Controls:** Minimize, Maximize/Restore, Close buttons on the far right (Windows) or far left (macOS).
  - On hover: each button shows a subtle background highlight.
  - Close button turns red on hover.
- `[ ]` **Title Text:** Shows `[filename] — [project folder name] — AutoPilot-ML`.
  - When file has unsaved changes: shows a dot `●` before the filename.
  - When file is read-only: shows `[Read Only]` suffix.
- `[ ]` **Drag Region:** Entire title bar area is draggable to move the window.
- `[ ]` **Double-Click:** Double-clicking the title bar maximizes/restores the window.

### 1.2 Web-Based Title Bar (Browser Version)
- `[ ]` **Favicon:** Custom AutoPilot-ML icon in the browser tab.
- `[ ]` **Page Title:** Dynamically updates to `[filename] — AutoPilot-ML IDE`.
- `[ ]` **Top Menu Bar** sits directly at the top of the page (no OS title bar).

---

## 2. TOP MENU BAR

### 2.1 Structure
A horizontal bar at the very top of the IDE with clickable labels. When you click one, a dropdown appears. When a dropdown is open, hovering over another label instantly switches to that dropdown (no second click needed).

### 2.2 File Menu
| Item | Shortcut | Interaction |
|------|----------|-------------|
| New File | Ctrl+N | Creates a new untitled tab in the editor. Opens a file name prompt if in Explorer context. |
| New Window | Ctrl+Shift+N | Opens a brand new IDE window (Electron) or browser tab (Web). |
| Open File... | Ctrl+O | Opens the OS native file picker dialog. Selected file opens in a new tab. |
| Open Folder... | Ctrl+K Ctrl+O | Opens the OS native folder picker. Replaces the current workspace Explorer with the new folder tree. |
| Open Recent | → | Sub-menu slides out showing the 10 most recently opened files and folders. Clicking one opens it. |
| Save | Ctrl+S | Saves the currently active file. If untitled, opens "Save As" dialog. Tab dot `●` disappears. |
| Save As... | Ctrl+Shift+S | Opens OS "Save As" dialog to save to a new location. |
| Save All | Ctrl+K S | Saves all open files with unsaved changes at once. |
| Auto Save | (toggle) | Checkmark toggle. When enabled, files auto-save after 1 second of inactivity. |
| Close Editor | Ctrl+W | Closes the currently active editor tab. If unsaved, prompts "Do you want to save?" with Save/Don't Save/Cancel. |
| Close All | Ctrl+K Ctrl+W | Closes all open editor tabs. Prompts for each unsaved file. |
| Exit | Alt+F4 | Closes the entire IDE. Prompts for unsaved files. |

### 2.3 Edit Menu
| Item | Shortcut | Interaction |
|------|----------|-------------|
| Undo | Ctrl+Z | Reverts the last text change in the active editor. Works with the full undo stack. |
| Redo | Ctrl+Y / Ctrl+Shift+Z | Re-applies the last undone change. |
| Cut | Ctrl+X | Cuts the selected text. If nothing is selected, cuts the entire current line. |
| Copy | Ctrl+C | Copies the selected text. If nothing is selected, copies the entire current line. |
| Paste | Ctrl+V | Pastes clipboard content at the cursor. If pasting multiple lines, auto-indents. |
| Find | Ctrl+F | Opens the in-file Find widget at the top of the editor. |
| Replace | Ctrl+H | Opens the Find & Replace widget with an additional "Replace" input field. |
| Find in Files | Ctrl+Shift+F | Opens the global Search sidebar and focuses the search input. |
| Toggle Line Comment | Ctrl+/ | Adds or removes `//` or `#` comment prefix on the current line(s). |
| Toggle Block Comment | Ctrl+Shift+/ | Wraps selection in `/* */` or equivalent block comment syntax. |
| Emmet: Expand Abbreviation | Tab | In HTML files, typing `div.container>ul>li*5` and pressing Tab expands into full HTML. |
| Format Document | Shift+Alt+F | Auto-formats the entire file using the configured formatter (Prettier, Black, etc.). |
| Format Selection | Ctrl+K Ctrl+F | Auto-formats only the selected lines. |

### 2.4 Selection Menu
| Item | Shortcut | Interaction |
|------|----------|-------------|
| Select All | Ctrl+A | Selects all text in the active editor. |
| Expand Selection | Shift+Alt+→ | Smartly expands selection outward (word → expression → statement → block → function → file). |
| Shrink Selection | Shift+Alt+← | Reverses Expand Selection, narrowing the scope. |
| Copy Line Up | Shift+Alt+↑ | Duplicates the current line above. |
| Copy Line Down | Shift+Alt+↓ | Duplicates the current line below. |
| Move Line Up | Alt+↑ | Moves the current line one position up. |
| Move Line Down | Alt+↓ | Moves the current line one position down. |
| Add Cursor Above | Ctrl+Alt+↑ | Adds a new blinking cursor on the line above. All cursors type simultaneously. |
| Add Cursor Below | Ctrl+Alt+↓ | Adds a new blinking cursor on the line below. |
| Add Cursors to Line Ends | Ctrl+Shift+L | Adds a cursor at the end of every selected line for bulk editing. |
| Select All Occurrences | Ctrl+Shift+L | Selects every occurrence of the current word/selection in the file. |

### 2.5 View Menu
| Item | Shortcut | Interaction |
|------|----------|-------------|
| Command Palette | Ctrl+Shift+P | Opens the Command Palette overlay at the top of the editor. |
| Open View... | — | Sub-menu listing all toggleable panels (Explorer, Search, Terminal, etc.). |
| Appearance | → | Sub-menu: Full Screen, Zen Mode, Toggle Sidebar, Toggle Panel, Toggle Activity Bar. |
| Zoom In | Ctrl+= | Increases the entire IDE font size and UI scale by one step. |
| Zoom Out | Ctrl+- | Decreases the entire IDE font size and UI scale by one step. |
| Reset Zoom | Ctrl+0 | Resets to the default zoom level. |
| Toggle Word Wrap | Alt+Z | Toggles whether long lines wrap or scroll horizontally. |
| Toggle Minimap | — | Shows/hides the code minimap on the right side of the editor. |
| Toggle Breadcrumbs | — | Shows/hides the breadcrumb path bar above the editor. |
| Toggle Sidebar | Ctrl+B | Slides the left sidebar open/closed with animation. |
| Toggle Panel | Ctrl+J | Slides the bottom panel (Terminal) up/down with animation. |

### 2.6 Go Menu
| Item | Shortcut | Interaction |
|------|----------|-------------|
| Go to File... | Ctrl+P | Opens Quick Open overlay (fuzzy search across all project files). |
| Go to Symbol... | Ctrl+Shift+O | Lists all functions, classes, variables in the current file for quick jump. |
| Go to Symbol in Workspace | Ctrl+T | Searches all symbols across the entire project. |
| Go to Definition | F12 | Jumps to where the symbol under the cursor was defined (opens file if needed). |
| Go to Type Definition | — | Jumps to the type definition of the symbol. |
| Go to Implementation | Ctrl+F12 | Jumps to the implementation of an interface or abstract method. |
| Peek Definition | Alt+F12 | Opens a small inline preview window showing the definition without navigating away. |
| Go to Line | Ctrl+G | Opens a small input asking for a line number, then jumps to that line. |
| Go Back | Alt+← | Navigates back to the previous cursor position (even across files). |
| Go Forward | Alt+→ | Navigates forward in cursor history. |

### 2.7 Run Menu
| Item | Shortcut | Interaction |
|------|----------|-------------|
| Start Debugging | F5 | Launches the configured debugger (Python, Node, etc.). Opens Debug Console panel. |
| Run Without Debugging | Ctrl+F5 | Runs the active script without attaching the debugger. |
| Stop Debugging | Shift+F5 | Stops the running debug session. |
| Restart Debugging | Ctrl+Shift+F5 | Stops and restarts the debug session. |
| Add Configuration | — | Creates a `launch.json` file with debug configs. |
| Step Over | F10 | Executes the current line and moves to the next (doesn't enter functions). |
| Step Into | F11 | Steps into the function call on the current line. |
| Step Out | Shift+F11 | Steps out of the current function back to the caller. |
| Toggle Breakpoint | F9 | Adds/removes a red dot breakpoint on the current line's gutter. |

### 2.8 Terminal Menu
| Item | Shortcut | Interaction |
|------|----------|-------------|
| New Terminal | Ctrl+` | Opens a new integrated terminal tab in the bottom panel. |
| Split Terminal | — | Splits the current terminal pane side-by-side. |
| Run Task... | — | Opens a picker listing configured tasks from `tasks.json`. |
| Run Build Task | Ctrl+Shift+B | Runs the default build task. |

### 2.9 Help Menu
| Item | Shortcut | Interaction |
|------|----------|-------------|
| Welcome | — | Opens the Welcome tab with tips, recent projects, and quick-start links. |
| Documentation | — | Opens the official documentation site in the default browser. |
| Release Notes | — | Opens a tab showing the changelog for the current version. |
| Report Issue | — | Opens the GitHub issues page in the browser. |
| Toggle Developer Tools | Ctrl+Shift+I | Opens the browser/Electron DevTools panel. |
| About | — | Shows a modal with the IDE version, build date, Electron version, and credits. |

---

## 3. ACTIVITY BAR (Far-Left Icon Strip)

A narrow vertical strip (~48px wide) on the far left edge containing icon buttons.

### 3.1 Icon List (Top Section, Vertical)
| Icon | Tooltip | Click Behavior |
|------|---------|----------------|
| 📁 Files | Explorer | Toggles the Explorer sidebar. If another sidebar is open, switches to Explorer. |
| 🔍 Search | Search | Toggles the Global Search sidebar. |
| 🔀 Source Control | Source Control | Toggles Git sidebar showing changed files, staging area, and commit input. |
| 🐛 Run & Debug | Run and Debug | Toggles the Debug sidebar with breakpoints, call stack, and variable inspection. |
| 🧩 Extensions | Extensions | Toggles the Extensions marketplace sidebar for installing plugins. |
| 🤖 AI Chat | AI Chat (Cmd+L) | Toggles the AI Chat sidebar on the right side. |

### 3.2 Icon List (Bottom Section, Pinned to Bottom)
| Icon | Tooltip | Click Behavior |
|------|---------|----------------|
| 👤 Account | Account | Opens account menu (Sign In, Sync Settings). |
| ⚙️ Settings | Settings | Opens the full Settings tab (or a modal in our web version). |

### 3.3 Interactions
- `[ ]` **Active State:** The active icon has a left border highlight (2px accent color) and a brighter icon.
- `[ ]` **Hover State:** Icon brightens on hover with a subtle tooltip appearing after 500ms delay.
- `[ ]` **Badge Indicators:** Source Control icon shows a number badge (e.g., `3`) for pending changes. Extensions shows a badge for available updates.
- `[ ]` **Drag & Reorder:** Icons can be dragged up/down to reorder them.
- `[ ]` **Context Menu (Right-Click):** Options to hide individual icons.

---

## 4. PRIMARY SIDEBAR (Left Panel)

### 4.1 Sidebar Header
- `[ ]` **Title:** All-caps label (e.g., "EXPLORER", "SEARCH") with a semi-transparent color.
- `[ ]` **Collapse Button:** `...` icon to collapse sections.

### 4.2 Explorer View

#### 4.2.1 File Tree
- `[ ]` **Root Folder Header:** Shows the project name in all-caps bold (e.g., "AUTOPILOT-ML"). Clicking it collapses/expands the entire tree.
- `[ ]` **Folders:** Display with a folder icon (📁) that changes to an open folder icon (📂) when expanded.
  - Click to expand/collapse.
  - Small chevron arrow `▶` / `▼` to the left rotates on toggle.
- `[ ]` **Files:** Display with a file-type-specific icon:
  - `.py` → Python blue/yellow logo
  - `.js` → JavaScript yellow logo
  - `.ts` → TypeScript blue logo
  - `.jsx` / `.tsx` → React blue atom logo
  - `.html` → HTML5 orange logo
  - `.css` → CSS3 blue logo
  - `.json` → JSON yellow `{}` icon
  - `.md` → Markdown `M↓` icon
  - `.yml` / `.yaml` → YAML gear icon
  - `.gitignore` → Git red logo
  - `.env` → Key/lock icon
  - `Dockerfile` → Docker whale logo
  - `requirements.txt` → Python package icon
  - `package.json` → npm red logo
  - `.png` / `.jpg` / `.svg` → Image landscape icon
  - Default → Generic white file icon

#### 4.2.2 File Tree Interactions
- `[ ]` **Single Click:** Opens file in "Preview Mode" (italic tab title, replaced if you click another file).
- `[ ]` **Double Click:** Opens file in "Pinned Mode" (normal tab title, stays open permanently).
- `[ ]` **Hover:** Row background highlights subtly. Action icons appear on the right (New File, New Folder, Refresh, Collapse All for root).
- `[ ]` **Active File:** Currently open file has a highlighted background row in the tree.
- `[ ]` **Unsaved Indicator:** Dot `●` appears next to the filename in the tree if the file has unsaved changes.
- `[ ]` **Drag & Drop:** Files can be dragged between folders. A blue insertion line shows where they'll land.
- `[ ]` **Right-Click Context Menu:**
  - New File
  - New Folder
  - Reveal in File Explorer (opens OS file manager)
  - Open in Integrated Terminal (opens terminal `cd`'d to that folder)
  - Cut / Copy / Paste
  - Copy Path (absolute)
  - Copy Relative Path
  - Rename (F2) — inline text field replaces the filename
  - Delete — confirmation dialog: "Are you sure you want to delete 'filename'?" with Delete/Cancel

#### 4.2.3 Explorer Action Toolbar
A row of small icon buttons that appear at the top-right of the Explorer header:
- `[ ]` **New File** (`+` icon): Prompts for filename, creates file in the currently selected folder.
- `[ ]` **New Folder** (folder `+` icon): Prompts for folder name, creates folder.
- `[ ]` **Refresh** (circular arrow): Re-reads the file system and refreshes the tree. Icon spins during refresh.
- `[ ]` **Collapse All** (double chevron): Collapses every expanded folder in the tree.

#### 4.2.4 Open Editors Section
- `[ ]` Above the file tree, a collapsible "OPEN EDITORS" section lists all currently open tabs.
- `[ ]` Each entry shows the file icon + name. Unsaved files show `●`.
- `[ ]` Hovering shows an `×` close button on the right.
- `[ ]` Clicking an entry switches to that editor tab.

#### 4.2.5 Outline Section
- `[ ]` Below the file tree, a collapsible "OUTLINE" section.
- `[ ]` Shows a tree of all symbols (classes, functions, variables) in the currently active file.
- `[ ]` Clicking a symbol scrolls the editor to that location.

### 4.3 Search View
- `[ ]` **Search Input:** Text field with placeholder "Search". Typing starts searching across all files.
- `[ ]` **Include/Exclude Patterns:** Expandable inputs to filter by file glob (e.g., `*.py`) or exclude (e.g., `node_modules`).
- `[ ]` **Options Row:** Toggle buttons for Case Sensitive (Aa), Whole Word (ab), Regex (.*)
- `[ ]` **Results Tree:** Groups results by file. Each file expands to show matching lines with the match highlighted in yellow/orange.
- `[ ]` **Result Count:** "X results in Y files" shown at the top.
- `[ ]` **Click Result:** Jumps to the exact file and line, highlighting the match.
- `[ ]` **Replace Mode:** A second input field for replacement text. Each result gets an inline "Replace" button. A "Replace All" button at the top.

### 4.4 Source Control View
- `[ ]` **Commit Message Input:** Multi-line text area at the top with placeholder "Message (Ctrl+Enter to commit)".
- `[ ]` **Commit Button:** Checkmark icon. Clicking commits staged changes with the message.
- `[ ]` **Changes Section:** Lists all modified files with status indicators:
  - `M` (Modified) — orange
  - `U` (Untracked) — green
  - `D` (Deleted) — red
  - `R` (Renamed) — blue
- `[ ]` **Staging:** Clicking the `+` icon next to a file stages it. Clicking `-` unstages it.
- `[ ]` **Diff View:** Clicking a changed file opens a split diff editor showing old (red) vs new (green) content.
- `[ ]` **Branch Indicator:** Shows current branch name in the status bar.

### 4.5 Extensions View
- `[ ]` **Search Input:** "Search Extensions in Marketplace".
- `[ ]` **Installed Section:** Lists installed extensions with enable/disable/uninstall buttons.
- `[ ]` **Recommended Section:** Lists recommended extensions based on the project type.
- `[ ]` **Extension Card:** Shows icon, name, publisher, star rating, install count, and a short description.
- `[ ]` **Install Button:** Green "Install" button. After install, changes to "Uninstall" (red) and "Disable".

### 4.6 Sidebar Resize
- `[ ]` **Drag Handle:** The right edge of the sidebar is a 4px draggable border. Cursor changes to `col-resize`.
- `[ ]` **Min Width:** 170px. Cannot be dragged smaller.
- `[ ]` **Max Width:** 50% of the window.
- `[ ]` **Double-Click Resize:** Double-clicking the edge auto-fits the sidebar width to content.

---

## 5. EDITOR AREA (Central Region)

### 5.1 Editor Tabs (Tab Bar)

#### 5.1.1 Tab Structure
- `[ ]` **Tab Content:** File-type icon + filename + close button `×`.
- `[ ]` **Unsaved Tab:** Dot `●` replaces the `×` close icon. Clicking it still closes but prompts to save.
- `[ ]` **Preview Tab:** Tab title is in *italics*. Opening another file replaces this tab. Double-clicking pins it.
- `[ ]` **Active Tab:** Slightly brighter background, colored top border (accent color), and white text.
- `[ ]` **Inactive Tab:** Dimmer text, no top border, darker background.

#### 5.1.2 Tab Interactions
- `[ ]` **Click:** Switches to that file in the editor.
- `[ ]` **Middle-Click (Scroll Wheel Click):** Closes the tab instantly (no save prompt for saved files).
- `[ ]` **Double-Click:** Pins a preview tab (removes italic styling).
- `[ ]` **Drag:** Tabs can be dragged left/right to reorder. A blue insertion line shows placement.
- `[ ]` **Drag to Split:** Dragging a tab to the right edge of the editor area splits the editor and opens the file in a new pane.
- `[ ]` **Right-Click Context Menu:**
  - Close / Close Others / Close All / Close to the Right / Close Saved
  - Copy Path / Copy Relative Path
  - Reveal in Explorer Sidebar
  - Pin/Unpin Tab
  - Split Right / Split Down
- `[ ]` **Scroll Overflow:** When too many tabs are open, horizontal scroll arrows appear, or a `...` button opens a dropdown listing all open tabs.

### 5.2 Breadcrumbs Bar
- `[ ]` **Path Segments:** Shows `folder > subfolder > filename > ClassName > methodName`.
- `[ ]` **Click Segment:** Opens a dropdown listing siblings at that level (other files in the folder, other functions in the class).
- `[ ]` **Click Item in Dropdown:** Navigates to that file or symbol.

### 5.3 Code Editor Core

#### 5.3.1 Line Gutter (Left Column)
- `[ ]` **Line Numbers:** Sequential numbers, right-aligned. Active line number is highlighted/bold.
- `[ ]` **Folding Indicators:** Small `▼` arrows appear next to lines that start collapsible blocks (functions, classes, if-blocks). Clicking collapses the block and shows `...` with a fold count like `⋯ 15 lines`.
- `[ ]` **Breakpoints:** Clicking in the gutter margin (to the left of line numbers) places a red dot breakpoint. Right-clicking offers: Conditional Breakpoint, Logpoint, Hit Count Breakpoint.
- `[ ]` **Git Decorations:** Thin colored bars in the gutter:
  - Green bar = newly added line
  - Blue bar = modified line
  - Red triangle = deleted line(s)
  - Clicking a decoration opens an inline diff preview.

#### 5.3.2 Code Content Area
- `[ ]` **Cursor:** Blinking thin vertical bar. Blink rate is configurable.
- `[ ]` **Selection:** Selected text has a semi-transparent blue/purple highlight. All other occurrences of the same word get a subtle border highlight.
- `[ ]` **Current Line Highlight:** The line where the cursor sits has a very subtle background tint.
- `[ ]` **Bracket Matching:** When the cursor is on a `{`, `(`, or `[`, the matching closing bracket is highlighted and connected by a subtle colored guide line.
- `[ ]` **Bracket Pair Colorization:** Nested brackets are color-coded (gold → purple → cyan → gold...).
- `[ ]` **Indentation Guides:** Faint vertical lines at each indentation level. The active scope's guide is brighter.
- `[ ]` **Whitespace Rendering:** Optionally shows `·` for spaces and `→` for tabs.
- `[ ]` **Word Wrap:** Long lines either scroll horizontally or wrap to the next visual line.
- `[ ]` **Sticky Scroll:** As you scroll down inside a long class/function, the class/function header "sticks" to the top of the editor so you always know your scope context.

#### 5.3.3 Code Interactions
- `[ ]` **Click:** Places cursor at that position.
- `[ ]` **Double-Click:** Selects the entire word under the cursor.
- `[ ]` **Triple-Click:** Selects the entire line.
- `[ ]` **Shift+Click:** Extends selection from current cursor to clicked position.
- `[ ]` **Ctrl+Click on Symbol:** "Go to Definition" — navigates to where the symbol was defined.
- `[ ]` **Alt+Click:** Places an additional cursor at that position (multi-cursor editing).
- `[ ]` **Ctrl+D:** Selects the next occurrence of the current selection. Press again to select the one after that.
- `[ ]` **Scroll:** Mouse wheel scrolls vertically. Shift+Scroll scrolls horizontally.
- `[ ]` **Ctrl+Scroll:** Zooms the editor font size up/down.
- `[ ]` **Right-Click Context Menu:**
  - Go to Definition / Go to Type Definition / Go to Implementation
  - Peek Definition / Peek References
  - Find All References
  - Rename Symbol (F2) — highlights all references and lets you type a new name
  - Change All Occurrences
  - Format Document / Format Selection
  - Refactor... (Extract to function, Extract to variable, etc.)
  - Cut / Copy / Paste
  - Command Palette
  - AI: Edit with Cmd+K
  - AI: Explain This Code
  - AI: Generate Tests
  - AI: Add Documentation

#### 5.3.4 IntelliSense / Autocomplete
- `[ ]` **Trigger:** Appears automatically as you type, or manually with Ctrl+Space.
- `[ ]` **Dropdown List:** Shows matching suggestions with:
  - Icon indicating type (function, variable, class, keyword, snippet, file path)
  - Name of the suggestion
  - Type annotation (e.g., `: string`)
  - Source (e.g., which module it's from)
- `[ ]` **Detail Panel:** A side panel shows the full documentation/docstring for the highlighted suggestion.
- `[ ]` **Navigation:** Up/Down arrows move through the list. Enter or Tab accepts. Esc dismisses.
- `[ ]` **Fuzzy Matching:** Typing `clg` matches `console.log`. Matched characters are bolded in the list.

#### 5.3.5 Hover Information
- `[ ]` **Trigger:** Hovering over any symbol for 300ms.
- `[ ]` **Content:** Shows the type signature, docstring, and source module in a tooltip box.
- `[ ]` **Links:** The tooltip may contain clickable links like "Go to Definition" or "View Source".
- `[ ]` **Error Hover:** Hovering over a red squiggle shows the error message and may offer "Quick Fix..." links.

#### 5.3.6 Find & Replace Widget
- `[ ]` **Activation:** Ctrl+F opens a floating bar at the top-right of the editor.
- `[ ]` **Find Input:** Text field with match count "X of Y". Current match is highlighted brightly (orange), others are highlighted dimly (yellow).
- `[ ]` **Navigation:** Up/Down arrows or Enter/Shift+Enter jump between matches.
- `[ ]` **Options:** Toggle buttons for Match Case (Aa), Match Whole Word (ab|), Use Regex (.*).
- `[ ]` **Replace:** Ctrl+H expands the widget to show a Replace input. Buttons: Replace (single), Replace All.
- `[ ]` **Preserve Case:** When replacing, an option to preserve the case pattern of the original.
- `[ ]` **Close:** Esc or the `×` button. The highlight decorations are removed.

### 5.4 Minimap
- `[ ]` **Position:** A thin (~60px wide) scrollable overview of the entire file on the right edge of the editor.
- `[ ]` **Rendering:** Shows a tiny rendered version of the code with syntax coloring.
- `[ ]` **Viewport Indicator:** A semi-transparent rectangle on the minimap shows which portion of the file is currently visible.
- `[ ]` **Click:** Clicking a position on the minimap scrolls the editor to that section.
- `[ ]` **Drag:** Dragging the viewport indicator scrolls the editor smoothly.
- `[ ]` **Hover:** Shows a zoomed-in preview tooltip of that section.
- `[ ]` **Highlights:** Search matches, errors, warnings, and git changes are indicated as colored marks on the minimap.

### 5.5 Scrollbar
- `[ ]` **Vertical Scrollbar:** Thin, auto-hiding scrollbar on the right. Shows colored tick marks for: errors (red), warnings (yellow), search matches (orange), cursor position (blue).
- `[ ]` **Horizontal Scrollbar:** Appears only when content overflows horizontally (word wrap off).
- `[ ]` **Smooth Scrolling:** All scroll actions use smooth easing animation.

### 5.6 Split Editor
- `[ ]` **Split Right:** Ctrl+\\ or dragging a tab to the right creates a side-by-side split.
- `[ ]` **Split Down:** Dragging a tab to the bottom creates a top-bottom split.
- `[ ]` **Multiple Splits:** Up to a 2×2 grid (4 panes). Each pane has its own tab bar.
- `[ ]` **Resize Splits:** Dragging the divider resizes the panes. Double-clicking resets to 50/50.
- `[ ]` **Focus:** Clicking inside a pane makes it the "active" pane (slightly brighter border).
- `[ ]` **Same File in Two Panes:** Allowed. Changes in one pane are instantly reflected in the other.

### 5.7 Diff Editor
- `[ ]` **Side-by-Side Diff:** Shows the old version on the left (deletions in red) and new version on the right (additions in green).
- `[ ]` **Inline Diff:** Compact mode that shows changes inline with red/green backgrounds.
- `[ ]` **Navigation:** Buttons to jump to the next/previous change.
- `[ ]` **Revert Change:** An undo arrow icon next to each change block to revert that specific change.

---

## 6. BOTTOM PANEL (Terminal / Output / Problems)

### 6.1 Panel Structure
- `[ ]` **Resize Handle:** Top edge is a 4px draggable border. Cursor changes to `row-resize`.
- `[ ]` **Tab Bar:** Tabs for Terminal, Output, Problems, Debug Console, Ports.
- `[ ]` **Minimize:** Clicking the active tab or pressing Ctrl+J collapses the panel.
- `[ ]` **Maximize:** A maximize icon expands the panel to fill the full editor area.

### 6.2 Integrated Terminal
- `[ ]` **Shell:** Runs the system's default shell (PowerShell on Windows, bash/zsh on Mac/Linux).
- `[ ]` **Multiple Terminals:** `+` button creates new terminal tabs. Each can run independently.
- `[ ]` **Split Terminal:** Split icon creates a side-by-side terminal.
- `[ ]` **Kill Terminal:** Trash can icon kills the shell process and closes the tab.
- `[ ]` **Terminal Selector Dropdown:** Shows a list of all terminal instances with names.
- `[ ]` **Copy/Paste:** Ctrl+C copies selected text (or sends SIGINT if nothing selected). Ctrl+V pastes.
- `[ ]` **Link Detection:** URLs and file paths in terminal output are clickable. Ctrl+Click opens them.
- `[ ]` **AI in Terminal (Cursor Feature):** Pressing Cmd+K in the terminal opens an AI prompt. You type a natural language command ("list all python files"), and the AI auto-fills the correct bash command.

### 6.3 Problems Panel
- `[ ]` **Error List:** Shows all syntax errors and warnings from all open files.
- `[ ]` **Columns:** Icon (error/warning/info), Message, Source (linter name), File, Line Number.
- `[ ]` **Click:** Clicking an error opens the file and jumps to the exact line.
- `[ ]` **Filter:** Filter by file, severity, or source.
- `[ ]` **Badge:** The Problems tab shows a count badge (e.g., `⚠ 3 ✕ 1`).

### 6.4 Output Panel
- `[ ]` **Channel Selector:** Dropdown to select which extension/service's output to view (e.g., "Python Language Server", "Git", "Tasks").
- `[ ]` **Read-Only:** Output text is not editable, only scrollable.
- `[ ]` **Clear:** Button to clear all output.

### 6.5 Debug Console
- `[ ]` **REPL:** When debugging, you can type expressions to evaluate in the current scope.
- `[ ]` **Output:** Shows `console.log` / `print()` output from the debugged program.
- `[ ]` **Object Inspector:** Expandable tree view for complex objects.

---

## 7. STATUS BAR (Bottom Edge)

A thin horizontal strip at the very bottom of the IDE (about 22px tall).

### 7.1 Left Section
| Element | Display | Click Behavior |
|---------|---------|----------------|
| Branch Indicator | `🔀 main` | Opens a branch picker dropdown to switch or create branches. |
| Sync Status | `↑0 ↓2` | Shows pending push/pull counts. Clicking syncs (pull + push). |
| Error/Warning Count | `✕ 0 ⚠ 3` | Clicking opens the Problems panel. |

### 7.2 Right Section
| Element | Display | Click Behavior |
|---------|---------|----------------|
| Cursor Position | `Ln 42, Col 18` | Clicking opens "Go to Line" dialog. |
| Selection Info | `3 selected` | Shows how many characters/lines are selected. |
| Indentation | `Spaces: 4` | Clicking opens a dropdown to switch between Tabs/Spaces and set indent size. |
| Encoding | `UTF-8` | Clicking opens dropdown to change file encoding. |
| End of Line | `LF` or `CRLF` | Clicking toggles between line ending formats. |
| Language Mode | `Python` | Clicking opens a dropdown to manually change the syntax highlighting language. |
| Notification Bell | 🔔 | Shows count of unread notifications. Clicking opens notification center. |
| AI Model Selector | `GPT-4` or `llama3.2` | Clicking opens a dropdown to switch the active AI model. |

### 7.3 Interactions
- `[ ]` **Background Color:** Changes based on context:
  - Normal: dark gray/blue
  - Debugging: orange
  - No Folder Open: purple
  - Remote Connection: green
- `[ ]` **Hover:** Each element shows a tooltip describing what it is.

---

## 8. AI CHAT SIDEBAR (Right Panel)

### 8.1 Structure
- `[ ]` **Position:** Right side of the IDE, resizable. Toggles with Ctrl+L or clicking the AI icon in the Activity Bar.
- `[ ]` **Header:** "AI Chat" title with a `+` (New Chat), History icon, and close `×`.
- `[ ]` **Chat History:** Scrollable list of past conversations. Clicking one loads it.

### 8.2 Message Types
- `[ ]` **User Message:** Right-aligned bubble with the user's text. Shows avatar/icon.
- `[ ]` **AI Message:** Left-aligned. Shows:
  - Thinking indicator (animated dots or spinner) while generating.
  - Markdown-formatted text (headings, bold, lists, links).
  - Code blocks with syntax highlighting and a "Copy" button.
  - **"Apply" button** on code blocks that auto-injects the code into the correct file and location.
  - **Diff View** showing proposed changes as red (removed) / green (added) lines.
- `[ ]` **System Message:** Centered, gray text for status messages.

### 8.3 Input Area
- `[ ]` **Text Input:** Multi-line text area at the bottom. Auto-grows up to ~6 lines then scrolls.
- `[ ]` **Send Button:** Arrow icon to the right. Grays out when input is empty.
- `[ ]` **Submit:** Enter sends. Shift+Enter adds a new line.
- `[ ]` **@-Mentions:** Typing `@` opens a dropdown picker with:
  - **Files:** List of all files in the project. Selected file's content is included in the AI context.
  - **Folders:** Include an entire folder.
  - **Code Symbols:** Tag a specific function or class.
  - **Docs:** Reference external documentation (e.g., `@React Docs`).
  - **Web:** Include a URL for the AI to read.
  - **Codebase:** Tell the AI to search the entire indexed codebase.
- `[ ]` **Image Paste:** Pasting or dragging an image into the chat sends it as visual context.
- `[ ]` **Model Selector:** Dropdown in the input area to switch between AI models (GPT-4, Claude, Local LLM).

### 8.4 Code Apply Flow
When the AI generates code with an "Apply" button:
1. User clicks **"Apply"**.
2. The editor opens the target file (if not already open).
3. A **Diff View** is shown in the editor: old code (red) vs. proposed new code (green).
4. **Accept** (green checkmark) applies the changes. **Reject** (red X) discards them.
5. If the AI modified multiple files, each file gets its own diff view, and the user can Accept/Reject each individually.

---

## 9. COMMAND PALETTE & QUICK OPEN

### 9.1 Command Palette (Ctrl+Shift+P)
- `[ ]` **Overlay:** A floating text input at the top-center of the editor, ~600px wide.
- `[ ]` **Prefix:** Input starts with `>` indicating command mode.
- `[ ]` **Fuzzy Search:** Typing filters the list of all available commands. Matching characters are bolded.
- `[ ]` **Results List:** Scrollable dropdown showing command names with their keyboard shortcuts on the right.
- `[ ]` **Categories:** Commands are grouped (e.g., "Git:", "View:", "Editor:", "AI:").
- `[ ]` **Recently Used:** Most recently used commands appear at the top.
- `[ ]` **Execute:** Clicking or pressing Enter on a command executes it immediately.
- `[ ]` **Dismiss:** Esc or clicking outside closes the palette.

### 9.2 Quick Open (Ctrl+P)
- `[ ]` **Same Overlay** as Command Palette but without the `>` prefix.
- `[ ]` **File Search:** Fuzzy searches across all filenames in the project.
- `[ ]` **Results:** Shows file icon + filename + relative path. Matched characters are bolded.
- `[ ]` **Preview:** Arrowing through results shows a preview of the file in the background editor.
- `[ ]` **Open:** Enter opens the file in a new tab. Ctrl+Enter opens in a split pane.
- `[ ]` **Special Prefixes:**
  - `>` → Switch to Command Palette mode
  - `@` → Go to Symbol in file
  - `#` → Go to Symbol in workspace
  - `:` → Go to Line number
  - `?` → Show help

---

## 10. INLINE AI FEATURES (Cmd+K / Ghost Text)

### 10.1 Inline Edit (Cmd+K)
- `[ ]` **Activation:** Select code (or place cursor) and press Cmd+K / Ctrl+K.
- `[ ]` **Input Box:** A floating text input appears directly in the editor, inline with the code.
- `[ ]` **Prompt:** User types a natural-language instruction (e.g., "Add error handling", "Convert to async").
- `[ ]` **Generation:** AI generates the replacement code. Shows as an inline diff:
  - Lines to be removed are highlighted in red with strikethrough.
  - Lines to be added are highlighted in green.
- `[ ]` **Accept/Reject:**
  - Enter or Ctrl+Enter → Accept the changes.
  - Esc → Reject and revert to original code.
  - Tab → Accept and move to the next suggestion.
- `[ ]` **Iteration:** User can type additional instructions to refine the generation without starting over.

### 10.2 Ghost Text / Tab Completion
- `[ ]` **Trigger:** As you type, a secondary fast LLM predicts the next characters/lines.
- `[ ]` **Display:** Predicted text appears in gray/dimmed color ahead of the cursor.
- `[ ]` **Accept:** Pressing Tab accepts the entire ghost text suggestion.
- `[ ]` **Partial Accept:** Ctrl+→ accepts one word at a time.
- `[ ]` **Dismiss:** Continue typing normally ignores the suggestion. Esc explicitly dismisses.
- `[ ]` **Multi-Line:** Ghost text can predict multiple lines. Shows up to ~5 lines of prediction.

### 10.3 AI Quick Actions (Lightbulb)
- `[ ]` **Trigger:** When the cursor is on a line with an error or when code can be refactored, a yellow lightbulb 💡 appears in the gutter.
- `[ ]` **Click:** Opens a dropdown of AI-powered quick fixes:
  - "Fix this error"
  - "Explain this error"
  - "Generate documentation"
  - "Generate unit tests"
  - "Optimize this code"
  - "Extract to function"

---

## 11. COMPOSER / AGENT MODE

### 11.1 Activation
- `[ ]` **Ctrl+I** or clicking "Composer" in the AI chat sidebar.
- `[ ]` **Full-Screen Overlay:** Takes over the entire editor area.

### 11.2 Agent Capabilities
- `[ ]` **Plan Generation:** AI reads the user's request and generates a step-by-step plan listing all files to create/modify.
- `[ ]` **Plan Approval:** User sees the plan and can edit steps or approve with "Execute".
- `[ ]` **Multi-File Editing:** Agent creates new files, modifies existing ones, and deletes obsolete ones — all tracked in a change log.
- `[ ]` **Terminal Execution:** Agent can run terminal commands (npm install, pip install, etc.) and read the output.
- `[ ]` **Error Recovery:** If a command fails or code has errors, the agent reads the error, debugs itself, and retries.
- `[ ]` **Progress Indicator:** Shows a live progress bar with the current step (e.g., "Step 3/7: Creating API routes...").
- `[ ]` **Undo All:** A single "Revert All Changes" button to undo everything the agent did.

### 11.3 Change Log View
- `[ ]` **Left Panel:** List of all files touched, with icons:
  - 🟢 Created
  - 🟡 Modified
  - 🔴 Deleted
- `[ ]` **Right Panel:** Diff view for the selected file.
- `[ ]` **Per-File Accept/Reject:** Each file can be individually accepted or rejected.

---

## 12. SETTINGS & PREFERENCES

### 12.1 Settings UI (Full Tab)
- `[ ]` **Search Bar:** Fuzzy search across all settings.
- `[ ]` **Categories (Left Nav):**
  - Text Editor (Font, Size, Tab Size, Word Wrap, Minimap, Cursor Style)
  - Workbench (Theme, Icon Theme, Activity Bar, Sidebar Position)
  - Window (Title Bar Style, Zoom Level)
  - Features (Terminal, Breadcrumbs, Sticky Scroll)
  - Extensions (Per-extension settings)
  - AI (Model, Temperature, Max Tokens, Context Window)
- `[ ]` **Setting Types:**
  - Toggle switches (boolean)
  - Dropdown selectors (enum)
  - Number inputs with +/- buttons
  - Text inputs
  - JSON editor (for complex settings)
- `[ ]` **Modified Indicator:** A blue bar on the left of settings you've changed from default.
- `[ ]` **Reset:** Each setting has a gear icon to reset to default.

### 12.2 Keyboard Shortcuts Editor
- `[ ]` **Searchable Table:** Lists all commands with their current keybinding.
- `[ ]` **Edit:** Double-clicking a keybinding lets you press a new key combo to reassign it.
- `[ ]` **Conflict Detection:** If the new shortcut conflicts with an existing one, a warning is shown.
- `[ ]` **Reset:** Right-click to reset to default binding.

### 12.3 Theme Selector
- `[ ]` **Color Themes:** Dark, Light, High Contrast, and community themes.
- `[ ]` **Live Preview:** Hovering over a theme name in the picker instantly previews it.
- `[ ]` **File Icon Themes:** Separate picker for file/folder icons (Material, Seti, etc.).
- `[ ]` **Custom Colors:** JSON-based customization of any individual UI color token.

---

## 13. KEYBOARD SHORTCUTS REFERENCE

### Navigation
| Shortcut | Action |
|----------|--------|
| Ctrl+P | Quick Open (file search) |
| Ctrl+Shift+P | Command Palette |
| Ctrl+G | Go to Line |
| Ctrl+Shift+O | Go to Symbol |
| F12 | Go to Definition |
| Alt+F12 | Peek Definition |
| Alt+← / Alt+→ | Navigate Back / Forward |
| Ctrl+Tab | Cycle through open tabs |

### Editing
| Shortcut | Action |
|----------|--------|
| Ctrl+X | Cut line (or selection) |
| Ctrl+C | Copy line (or selection) |
| Ctrl+Shift+K | Delete entire line |
| Alt+↑ / Alt+↓ | Move line up/down |
| Shift+Alt+↑ / Shift+Alt+↓ | Copy line up/down |
| Ctrl+/ | Toggle line comment |
| Ctrl+Shift+/ | Toggle block comment |
| Ctrl+] / Ctrl+[ | Indent / Outdent line |
| Ctrl+D | Select next occurrence |
| Ctrl+Shift+L | Select all occurrences |
| Ctrl+Z | Undo |
| Ctrl+Y | Redo |

### AI (Cursor/Antigravity-specific)
| Shortcut | Action |
|----------|--------|
| Ctrl+K | Inline AI Edit |
| Ctrl+L | Toggle AI Chat Sidebar |
| Ctrl+I | Open Composer/Agent Mode |
| Tab | Accept ghost text suggestion |
| Ctrl+→ | Accept one word of ghost text |
| Esc | Dismiss suggestion |

### View & Layout
| Shortcut | Action |
|----------|--------|
| Ctrl+B | Toggle Sidebar |
| Ctrl+J | Toggle Bottom Panel |
| Ctrl+\\ | Split Editor |
| Ctrl+1/2/3 | Focus Editor Group 1/2/3 |
| Ctrl+= / Ctrl+- | Zoom In / Out |
| F11 | Full Screen |
| Ctrl+Shift+E | Focus Explorer |
| Ctrl+Shift+F | Focus Search |
| Ctrl+Shift+G | Focus Source Control |

---

## 14. ANIMATIONS & MICRO-INTERACTIONS

### 14.1 Required Animations
- `[ ]` **Sidebar Toggle:** Slide in/out with 200ms ease-out. Content fades in 50ms after slide.
- `[ ]` **Panel Toggle:** Slide up/down with 200ms ease-out.
- `[ ]` **Tab Switch:** Instant (no animation on content), but tab underline slides with 150ms transition.
- `[ ]` **Dropdown Open:** Scale from 95% to 100% + fade in, 150ms ease-out.
- `[ ]` **Dropdown Close:** Scale to 95% + fade out, 100ms ease-in.
- `[ ]` **Modal Open:** Backdrop fades in 200ms + modal slides up from y+20px with 200ms spring.
- `[ ]` **Modal Close:** Reverse of open, 150ms.
- `[ ]` **Tooltip:** Fade in after 500ms hover delay, fade out 100ms.
- `[ ]` **Toast/Notification:** Slides in from the bottom-right with 300ms spring. Auto-dismisses after 5s with fade out.
- `[ ]` **Command Palette:** Drops down from top with 150ms ease-out. Closes with 100ms ease-in slide up.
- `[ ]` **AI Chat Messages:** Fade in + slide up from y+10px with 300ms spring (staggered for multiple messages).
- `[ ]` **Ghost Text:** Fades in with 100ms opacity transition.
- `[ ]` **Loading Spinners:** Smooth infinite rotation, 1s linear.
- `[ ]` **Progress Bars:** Width transition with 300ms ease-out. Striped animation at 1s linear loop.
- `[ ]` **Cursor Blink:** 530ms on / 530ms off (default VS Code blink rate).
- `[ ]` **Smooth Scrolling:** All scroll movements use 150ms ease-out.
- `[ ]` **Focus Ring:** 2px accent-colored outline appears on focused elements with 100ms transition.
- `[ ]` **Button Hover:** Background lightens/darkens with 100ms transition.
- `[ ]` **Button Press:** Slightly scales to 98% on mousedown, returns to 100% on mouseup.
- `[ ]` **Tree Item Expand:** Content slides down with 150ms ease-out. Chevron rotates 90° with 200ms transition.
- `[ ]` **File Explorer Drag:** Dragged item has 50% opacity. Drop zone shows a 2px blue line.
- `[ ]` **Shake Animation:** Invalid input (e.g., wrong shortcut) triggers a 300ms horizontal shake.
- `[ ]` **Green Flash:** When AI applies code, the editor briefly flashes a green tint (500ms fade out).

---

## 15. THEMING SYSTEM

### 15.1 Color Tokens (CSS Variables)
Every single color in the IDE must be a CSS variable. This enables instant full-theme switching.

```
/* Backgrounds */
--bg-main           /* Editor background */
--bg-sidebar        /* Sidebar background */
--bg-panel          /* Bottom panel background */
--bg-titlebar       /* Title bar background */
--bg-activitybar    /* Activity bar background */
--bg-statusbar      /* Status bar background */
--bg-tab-active     /* Active tab background */
--bg-tab-inactive   /* Inactive tab background */
--bg-input          /* Input field background */
--bg-dropdown       /* Dropdown menu background */
--bg-hover          /* Hover state background */
--bg-selection      /* Selected text background */
--bg-tooltip        /* Tooltip background */
--bg-notification   /* Toast notification background */

/* Text */
--text-primary      /* Main text color */
--text-secondary    /* Dimmed text (comments, placeholders) */
--text-disabled     /* Disabled elements */
--text-link         /* Clickable links */
--text-accent       /* Accent/brand color text */

/* Borders */
--border-primary    /* Main border color */
--border-focus      /* Focus ring color */
--border-active     /* Active element border */

/* Accent Colors */
--accent-primary    /* Primary brand color (buttons, active indicators) */
--accent-hover      /* Hovered accent */
--accent-pressed    /* Pressed accent */

/* Semantic */
--color-error       /* Red for errors */
--color-warning     /* Yellow for warnings */
--color-info        /* Blue for info */
--color-success     /* Green for success */
--color-added       /* Green for git additions */
--color-deleted     /* Red for git deletions */
--color-modified    /* Blue for git modifications */

/* Syntax Highlighting */
--syntax-keyword    /* if, else, return, class, def */
--syntax-string     /* "hello world" */
--syntax-number     /* 42, 3.14 */
--syntax-comment    /* # this is a comment */
--syntax-function   /* functionName() */
--syntax-variable   /* variableName */
--syntax-type       /* ClassName, TypeName */
--syntax-constant   /* TRUE, NULL, PI */
--syntax-operator   /* +, -, =, ==, => */
--syntax-tag        /* HTML tags */
--syntax-attribute  /* HTML attributes */
```

### 15.2 Theme Presets
- `[ ]` **Dark (Default):** Deep charcoal backgrounds, white text, blue accent.
- `[ ]` **Light:** White/light gray backgrounds, dark text, blue accent.
- `[ ]` **Modern:** Midnight blue/purple tinted backgrounds, cyan accent, vibrant syntax colors.
- `[ ]` **High Contrast:** Pure black background, maximum contrast colors, thick borders.

---

*This specification covers every interaction, animation, and feature required for a production-grade AI Code Editor. Use it as the master checklist for building AutoPilot-ML IDE.*
