document.addEventListener('DOMContentLoaded', () => {
    // ===== UI ELEMENT REFERENCES =====
    const chatContainer = document.getElementById('chatContainer');
    const chatContent = document.getElementById('chatContent');
    const userInput = document.getElementById('userInput');
    const sendBtn = document.getElementById('sendBtn');
    const appPreview = document.getElementById('appPreview');
    const monacoContainer = document.getElementById('monacoEditor');
    const tabBar = document.getElementById('tabBar');
    const breadcrumbFile = document.getElementById('breadcrumbFile');
    
    // Activity Bar
    const actExplorer = document.getElementById('act-explorer');
    const actSearch = document.getElementById('act-search');
    const actSourceControl = document.getElementById('act-sourcecontrol');
    const actDebug = document.getElementById('act-debug');
    const actExtensions = document.getElementById('act-extensions');
    const actSettings = document.getElementById('act-settings');
    
    // Sidebar
    const primarySidebar = document.getElementById('primarySidebar');
    const primarySidebarTitle = document.getElementById('primarySidebarTitle');
    const sidebarExplorer = document.getElementById('sidebar-explorer');
    const sidebarSearch = document.getElementById('sidebar-search');
    const sidebarSourceControl = document.getElementById('sidebar-sourcecontrol');
    let isLeftSidebarOpen = false;
    
    // Explorer
    const btnNewFile = document.getElementById('btnNewFile');
    const btnNewFolder = document.getElementById('btnNewFolder');
    const btnRefresh = document.getElementById('btnRefresh');
    const btnCollapseAll = document.getElementById('btnCollapseAll');
    
    // Overlays
    const cmdKMenu = document.getElementById('cmdKMenu');
    const cmdKInput = document.getElementById('cmdKInput');
    const goToLineOverlay = document.getElementById('goToLineOverlay');
    const goToLineInput = document.getElementById('goToLineInput');
    const commandPaletteOverlay = document.getElementById('commandPaletteOverlay');
    const commandPaletteInput = document.getElementById('commandPaletteInput');
    const commandPaletteList = document.getElementById('commandPaletteList');
    
    // Settings
    const settingsModal = document.getElementById('settingsModal');
    const closeSettingsBtn = document.getElementById('closeSettings');
    const themeSelect = document.getElementById('themeSelect');
    const fontSizeInput = document.getElementById('fontSizeInput');
    const wordWrapSelect = document.getElementById('wordWrapSelect');
    
    // Bottom Panel
    const bottomPanel = document.getElementById('bottomPanel');
    const panelResizeHandle = document.getElementById('panelResizeHandle');
    const btnClosePanel = document.getElementById('btnClosePanel');
    const terminalContainer = document.getElementById('terminal-container');
    
    // AI Sidebar elements
    const aiSidebar = document.getElementById('aiSidebar');
    const aiSidebarResizeHandle = document.getElementById('aiSidebarResizeHandle');
    const btnCloseChat = document.getElementById('btnCloseChat');
    const topBtnToggleChat = document.getElementById('topBtnToggleChat');
    
    // Status Bar
    const statusCursor = document.getElementById('statusCursor');
    const statusLanguage = document.getElementById('statusLanguage');
    const statusSelection = document.getElementById('statusSelection');
    
    // Context Menu
    const contextMenu = document.getElementById('contextMenu');
    
    // State
    let isCmdKOpen = false;
    let isSettingsOpen = false;
    let isPanelOpen = false;
    let isAiSidebarOpen = true;
    let aiSidebarWidth = 380;
    let panelHeight = 200;
    const clientId = Math.random().toString(36).substring(7);
    let editor = null;
    let isProgrammaticEdit = false;
    
    // ===== FILE STORE (Multi-Tab System) =====
    const fileStore = new Map();
    let activeFile = 'welcome';
    let tabOrder = ['welcome'];
    
    fileStore.set('welcome', {
        content: '# Welcome to AutoPilot-ML IDE\n# Your AI-powered coding assistant\n\n# Press Ctrl+K for inline AI editing\n# Press Ctrl+L to focus the AI chat\n# Press Ctrl+J to toggle the terminal\n\nprint("Hello, AutoPilot-ML!")\n',
        language: 'python',
        unsaved: false
    });
    
    // ===== FILE ICON HELPER =====
    function getFileIcon(filename) {
        const ext = filename.split('.').pop().toLowerCase();
        const icons = {
            py: `<svg width="16" height="16" viewBox="0 0 32 32" fill="none"><path d="M15.89 2.1c-6.86 0-6.52 3-6.52 3l.02 3.1h6.63v.93H6.84s-3.2-.08-3.2 4.4c0 4.46 2.8 4.26 2.8 4.26h2.15v-3c0-3.37 3.4-3.5 3.4-3.5h5.36c1.6 0 2.86-1.3 2.86-2.92V4.9c.02-1.63-1.25-2.8-2.83-2.8zm-3.3 1.9c.56 0 1.02.46 1.02 1.03 0 .57-.46 1.03-1.02 1.03a1.03 1.03 0 110-2.06z" fill="#3776AB"/><path d="M16.1 29.9c6.88 0 6.53-3 6.53-3l-.02-3.1h-6.63v-.93h9.18s3.2.08 3.2-4.4c0-4.46-2.8-4.26-2.8-4.26H23.4v3c0 3.37-3.4 3.5-3.4 3.5h-5.36c-1.6 0-2.86 1.3-2.86 2.92V27.1c-.02 1.63 1.25 2.8 2.83 2.8zm3.3-1.9c-.56 0-1.02-.46-1.02-1.03 0-.57.46-1.03 1.02-1.03a1.03 1.03 0 110 2.06z" fill="#FFD43B"/></svg>`,
            html: `<svg width="16" height="16" viewBox="0 0 32 32" fill="none"><path d="M4.6 2.5L6.8 27.2l9.2 2.6 9.2-2.5L27.4 2.5H4.6zm19.9 6.2h-3.4l-.2-2.1H8.8l.2 2.1h11.9l-.3 3.1H9.1l.2 2.1h11l-.8 8.6-3.5 1-3.5-.9-.2-2.8h-2l.3 4.4 5.3 1.5 5.3-1.5 1.1-12.6H11.2l-.2-2.1h13.2l.3-3.1z" fill="#E34F26"/></svg>`,
            css: `<svg width="16" height="16" viewBox="0 0 32 32" fill="none"><path d="M4.6 2.5L6.8 27.2l9.2 2.6 9.2-2.5L27.4 2.5H4.6zm15.9 19l-4.5 1.3-4.5-1.3-.3-3.8h2.3l.2 1.9 2.3.6 2.3-.6.3-2.8H8.5l-.7-7.5h16.4l-.2 2.1H10.7l.2 2.6h10.9l-.8 8.5z" fill="#1572B6"/></svg>`,
            js: `<svg width="16" height="16" viewBox="0 0 32 32" fill="none"><rect x="2" y="2" width="28" height="28" rx="2" fill="#F7DF1E"/><path d="M8.4 24.6l2.1-1.3c.4.7.8 1.3 1.6 1.3.8 0 1.4-.3 1.4-1.6v-8.7h2.6V23c0 2.7-1.6 3.9-3.8 3.9-2.1 0-3.3-1.1-3.9-2.3zm9.3-.3l2.1-1.2c.6.9 1.3 1.6 2.6 1.6 1.1 0 1.8-.5 1.8-1.3 0-.9-.7-1.2-2-1.7l-.7-.3c-2-.8-3.3-1.9-3.3-4.1 0-2 1.6-3.6 4-3.6 1.7 0 3 .6 3.9 2.2l-2.1 1.4c-.5-.9-1-1.2-1.8-1.2-.8 0-1.3.5-1.3 1.2 0 .8.5 1.1 1.7 1.6l.7.3c2.3 1 3.6 2 3.6 4.2 0 2.4-1.9 3.8-4.5 3.8-2.5 0-4.1-1.2-4.9-2.7z" fill="#000"/></svg>`,
            ts: `<svg width="16" height="16" viewBox="0 0 32 32" fill="none"><rect x="2" y="2" width="28" height="28" rx="2" fill="#3178C6"/><path d="M7 15.5h3v8.5h2.5v-8.5h3V13.5H7v2zm13.2-2v10.5h2.5V18l2.5 4.5h.2l2.5-4.5v6h2.5V13.5h-2.8l-2.3 4.5-2.3-4.5h-2.8z" fill="#fff"/></svg>`,
            json: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#F7DF1E" stroke-width="2"><path d="M4 6h2a2 2 0 0 1 2 2v2a2 2 0 0 0 2 2 2 2 0 0 0-2 2v2a2 2 0 0 1-2 2H4"></path><path d="M20 6h-2a2 2 0 0 0-2 2v2a2 2 0 0 1-2 2 2 2 0 0 1 2 2v2a2 2 0 0 0 2 2h2"></path></svg>`,
            md: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#519aba" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><path d="M14 2v6h6"></path><path d="M9 15l2 2 4-4"></path></svg>`,
        };
        return icons[ext] || `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><polyline points="14 2 14 8 20 8"></polyline></svg>`;
    }
    
    function getLangFromFilename(filename) {
        const ext = filename.split('.').pop().toLowerCase();
        const map = { py:'python', js:'javascript', ts:'typescript', html:'html', css:'css', json:'json', md:'markdown', yml:'yaml', yaml:'yaml', sh:'shell', bat:'bat' };
        return map[ext] || 'plaintext';
    }

    // ===== INITIALIZE MONACO EDITOR =====
    if (typeof require !== 'undefined') {
        require.config({ paths: { 'vs': 'https://cdnjs.cloudflare.com/ajax/libs/monaco-editor/0.40.0/min/vs' }});
        require(['vs/editor/editor.main'], function() {
            monaco.editor.defineTheme('cursorDark', {
                base: 'vs-dark', inherit: true, rules: [],
                colors: {
                    'editor.background': '#1e1e1e',
                    'editor.lineHighlightBackground': '#2a2a2a',
                    'editorBracketHighlight.foreground1': '#FFD700',
                    'editorBracketHighlight.foreground2': '#DA70D6',
                    'editorBracketHighlight.foreground3': '#179FFF',
                }
            });
            
            editor = monaco.editor.create(monacoContainer, {
                value: fileStore.get('welcome').content,
                language: 'python',
                theme: 'cursorDark',
                automaticLayout: true,
                minimap: { enabled: true, scale: 1, showSlider: 'mouseover' },
                fontSize: 13,
                fontFamily: "'JetBrains Mono', 'Fira Code', monospace",
                lineHeight: 22,
                padding: { top: 16, bottom: 16 },
                scrollbar: { verticalScrollbarSize: 8, horizontalScrollbarSize: 8 },
                bracketPairColorization: { enabled: true },
                guides: { bracketPairs: true, indentation: true },
                stickyScroll: { enabled: true },
                cursorBlinking: 'smooth',
                cursorSmoothCaretAnimation: 'on',
                smoothScrolling: true,
                renderWhitespace: 'selection',
                folding: true,
                foldingHighlight: true,
                showFoldingControls: 'always',
                lineNumbers: 'on',
                glyphMargin: true,
                wordWrap: 'off',
                suggest: { showIcons: true },
            });
            
            // ===== GHOST SUGGESTIONS (Inline Completions) =====
            monaco.languages.registerInlineCompletionsProvider('*', {
                provideInlineCompletions: async function(model, position, context, token) {
                    const textUntilPosition = model.getValueInRange({
                        startLineNumber: position.lineNumber,
                        startColumn: 1,
                        endLineNumber: position.lineNumber,
                        endColumn: position.column
                    });
                    let suggestion = "";
                    const text = textUntilPosition.trim();
                    if (text === 'def process_data(df):') suggestion = "\n    # Clean and process data\n    df = df.dropna()\n    return df";
                    else if (text === 'import pandas') suggestion = " as pd\nimport numpy as np";
                    else if (text === 'function') suggestion = " calculateTotal(items) {\n    return items.reduce((a, b) => a + b, 0);\n}";
                    
                    if (suggestion) {
                        return {
                            items: [{
                                insertText: suggestion,
                                range: new monaco.Range(position.lineNumber, position.column, position.lineNumber, position.column)
                            }]
                        };
                    }
                    return { items: [] };
                },
                freeInlineCompletions: function() {}
            });
            
            // --- Status Bar: Cursor Position ---
            editor.onDidChangeCursorPosition((e) => {
                statusCursor.textContent = `Ln ${e.position.lineNumber}, Col ${e.position.column}`;
            });
            
            // --- Status Bar: Selection Info ---
            editor.onDidChangeCursorSelection((e) => {
                const sel = e.selection;
                if (sel.isEmpty()) {
                    statusSelection.style.display = 'none';
                } else {
                    const text = editor.getModel().getValueInRange(sel);
                    const lines = text.split('\n').length;
                    const chars = text.length;
                    statusSelection.textContent = lines > 1 ? `${lines} lines selected` : `${chars} selected`;
                    statusSelection.style.display = 'flex';
                }
            });
            
            // --- Mark file unsaved on content change ---
            editor.onDidChangeModelContent(() => {
                if (isProgrammaticEdit) return;
                if (fileStore.has(activeFile)) {
                    const file = fileStore.get(activeFile);
                    if (!file.unsaved) {
                        file.unsaved = true;
                        updateTabUnsaved(activeFile, true);
                    }
                }
            });
            
            // --- Right-Click Context Menu ---
            monacoContainer.addEventListener('contextmenu', (e) => {
                e.preventDefault();
                showContextMenu(e.clientX, e.clientY);
            });
        });
    }

    // ===== NOTIFICATION SYSTEM =====
    function showNotification(message, type = 'info') {
        const container = document.getElementById('notificationContainer');
        const toast = document.createElement('div');
        toast.className = `notification-toast ${type}`;
        toast.innerHTML = `<span>${message}</span><span class="notif-close">×</span>`;
        container.appendChild(toast);
        gsap.to(toast, { opacity: 1, y: 0, duration: 0.3, ease: 'back.out(1.2)' });
        toast.querySelector('.notif-close').addEventListener('click', () => {
            gsap.to(toast, { opacity: 0, x: 40, duration: 0.2, onComplete: () => toast.remove() });
        });
        setTimeout(() => {
            if (toast.parentNode) gsap.to(toast, { opacity: 0, x: 40, duration: 0.3, onComplete: () => toast.remove() });
        }, 5000);
    }

    // ===== TAB MANAGEMENT =====
    tabBar.addEventListener('click', (e) => {
        const closeBtn = e.target.closest('.tab-close');
        if (closeBtn) {
            e.stopPropagation();
            const tab = closeBtn.closest('.tab');
            const filename = tab.getAttribute('data-file');
            if (filename) closeTab(filename);
            return;
        }
        const tab = e.target.closest('.tab');
        if (tab) {
            const filename = tab.getAttribute('data-file');
            if (filename) switchToFile(filename);
        }
    });

    tabBar.addEventListener('mousedown', (e) => {
        if (e.button === 1) {
            const tab = e.target.closest('.tab');
            if (tab) {
                e.preventDefault();
                const filename = tab.getAttribute('data-file');
                if (filename) closeTab(filename);
            }
        }
    });

    function createTab(filename, activate = true) {
        if (!tabOrder.includes(filename)) tabOrder.push(filename);
        
        let tab = tabBar.querySelector(`[data-file="${filename}"]`);
        if (!tab) {
            tab = document.createElement('div');
            tab.className = 'tab';
            tab.setAttribute('data-file', filename);
            tab.innerHTML = `
                ${getFileIcon(filename)}
                <span class="tab-name" style="margin-left:6px;">${filename}</span>
                <span class="tab-unsaved" style="display:none;">●</span>
                <span class="tab-close" title="Close (Ctrl+W)">×</span>
            `;
            
            // Insert before preview tab
            const previewTab = document.getElementById('tab-preview');
            if (previewTab) tabBar.insertBefore(tab, previewTab);
            else tabBar.appendChild(tab);
        }
        
        if (activate) switchToFile(filename);
        updateOpenEditors();
    }
    
    function closeTab(filename) {
        if (filename === 'welcome' && tabOrder.length <= 1) return; // Keep at least one
        
        const tab = tabBar.querySelector(`[data-file="${filename}"]`);
        if (tab) {
            gsap.to(tab, { width: 0, opacity: 0, duration: 0.15, onComplete: () => tab.remove() });
        }
        
        const idx = tabOrder.indexOf(filename);
        if (idx > -1) tabOrder.splice(idx, 1);
        
        if (activeFile === filename) {
            const nextFile = tabOrder[Math.max(0, idx - 1)] || tabOrder[0] || 'welcome';
            switchToFile(nextFile);
        }
        updateOpenEditors();
    }
    
    function switchToFile(filename) {
        activeFile = filename;
        
        // Update tab styles
        tabBar.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
        const tab = tabBar.querySelector(`[data-file="${filename}"]`);
        if (tab) tab.classList.add('active');
        
        // Handle preview tab
        if (filename === 'preview') {
            monacoContainer.style.visibility = 'hidden';
            appPreview.style.display = 'block';
            document.getElementById('tab-preview').classList.add('active');
            return;
        }
        
        monacoContainer.style.visibility = 'visible';
        appPreview.style.display = 'none';
        
        // Load file content into Monaco
        if (editor && fileStore.has(filename)) {
            const file = fileStore.get(filename);
            isProgrammaticEdit = true;
            editor.setValue(file.content);
            isProgrammaticEdit = false;
            const lang = file.language || getLangFromFilename(filename);
            monaco.editor.setModelLanguage(editor.getModel(), lang);
            statusLanguage.textContent = lang.charAt(0).toUpperCase() + lang.slice(1);
        } else if (editor) {
            isProgrammaticEdit = true;
            editor.setValue(`# ${filename}\n# New file`);
            isProgrammaticEdit = false;
            monaco.editor.setModelLanguage(editor.getModel(), getLangFromFilename(filename));
        }
        
        // Update breadcrumbs
        breadcrumbFile.textContent = filename;
        
        // Highlight in explorer
        document.querySelectorAll('.tree-item').forEach(t => t.classList.remove('active'));
        const treeItem = document.querySelector(`.tree-item[data-file="${filename}"]`);
        if (treeItem) treeItem.classList.add('active');
    }
    
    function updateTabUnsaved(filename, unsaved) {
        const tab = tabBar.querySelector(`[data-file="${filename}"]`);
        if (tab) {
            const dot = tab.querySelector('.tab-unsaved');
            const close = tab.querySelector('.tab-close');
            if (unsaved) {
                dot.style.display = 'inline'; close.style.display = 'none';
            } else {
                dot.style.display = 'none'; close.style.display = '';
            }
        }
    }

    // ===== OPEN EDITORS LIST =====
    function updateOpenEditors() {
        const list = document.getElementById('openEditorsList');
        const badge = document.getElementById('openEditorCount');
        list.innerHTML = '';
        badge.textContent = tabOrder.length;
        
        tabOrder.forEach(filename => {
            if (filename === 'preview') return;
            const item = document.createElement('div');
            item.className = 'tree-item indent' + (filename === activeFile ? ' active' : '');
            item.style.justifyContent = 'space-between';
            item.innerHTML = `<div style="display:flex; align-items:center; gap:6px; overflow:hidden;">${getFileIcon(filename)} <span class="tree-filename">${filename}</span></div><span class="open-editor-close" title="Close" style="font-size: 14px; opacity: 0; transition: opacity 0.1s;">×</span>`;
            item.addEventListener('click', (e) => {
                if (e.target.classList.contains('open-editor-close')) {
                    e.stopPropagation();
                    closeTab(filename);
                } else {
                    switchToFile(filename);
                }
            });
            item.addEventListener('mouseenter', () => { const c = item.querySelector('.open-editor-close'); if(c) c.style.opacity = '1'; });
            item.addEventListener('mouseleave', () => { const c = item.querySelector('.open-editor-close'); if(c) c.style.opacity = '0'; });
            list.appendChild(item);
        });
    }

    const btnCloseAllEditors = document.getElementById('btnCloseAllEditors');
    if (btnCloseAllEditors) {
        btnCloseAllEditors.addEventListener('click', (e) => {
            e.stopPropagation();
            [...tabOrder].forEach(f => closeTab(f));
        });
    }

    // ===== ACTIVITY BAR & SIDEBAR =====
    function switchActivityView(viewId) {
        const allViews = ['sidebar-explorer', 'sidebar-search', 'sidebar-sourcecontrol', 'sidebar-debug', 'sidebar-extensions'];
        const allIcons = [actExplorer, actSearch, actSourceControl, actDebug, actExtensions];
        const viewMap = {
            'act-explorer': 'sidebar-explorer',
            'act-search': 'sidebar-search',
            'act-sourcecontrol': 'sidebar-sourcecontrol',
            'act-debug': 'sidebar-debug',
            'act-extensions': 'sidebar-extensions'
        };
        
        const icon = document.getElementById(viewId);
        const isActive = icon && icon.classList.contains('active');
        
        allIcons.forEach(i => i.classList.remove('active'));
        
        if (viewId === 'act-settings') { toggleSettings(!isSettingsOpen); return; }
        if (viewId === 'act-account') {
            showNotification(`${icon.title} panel coming soon!`, 'info');
            return;
        }
        
        if (isActive && isLeftSidebarOpen) {
            gsap.to(primarySidebar, { width: 0, duration: 0.2, ease: 'power2.inOut', onComplete: () => { primarySidebar.style.display = 'none'; }});
            isLeftSidebarOpen = false;
            if (editor) setTimeout(() => editor.layout(), 250);
            return;
        }
        
        icon.classList.add('active');
        const targetView = viewMap[viewId];
        allViews.forEach(v => document.getElementById(v).style.display = v === targetView ? 'block' : 'none');
        
        // Update header
        const titles = { 'act-explorer': 'EXPLORER', 'act-search': 'SEARCH', 'act-sourcecontrol': 'SOURCE CONTROL', 'act-debug': 'RUN AND DEBUG', 'act-extensions': 'EXTENSIONS' };
        primarySidebarTitle.textContent = titles[viewId] || 'EXPLORER';
        document.getElementById('explorerActions').style.display = viewId === 'act-explorer' ? 'flex' : 'none';
        
        if (!isLeftSidebarOpen) {
            primarySidebar.style.display = 'flex';
            gsap.fromTo(primarySidebar, { width: 0 }, { width: 250, duration: 0.2, ease: 'power2.out' });
            isLeftSidebarOpen = true;
            if (editor) setTimeout(() => editor.layout(), 250);
        }
    }
    
    actExplorer.addEventListener('click', () => switchActivityView('act-explorer'));
    actSearch.addEventListener('click', () => switchActivityView('act-search'));
    actSourceControl.addEventListener('click', () => switchActivityView('act-sourcecontrol'));
    actDebug.addEventListener('click', () => switchActivityView('act-debug'));
    actExtensions.addEventListener('click', () => switchActivityView('act-extensions'));
    actSettings.addEventListener('click', () => switchActivityView('act-settings'));
    document.getElementById('act-account').addEventListener('click', () => switchActivityView('act-account'));

    // ===== TOP BAR ACTIONS =====
    const topBtnSettings = document.getElementById('topBtnSettings');
    if (topBtnSettings) topBtnSettings.addEventListener('click', () => switchActivityView('act-settings'));
    
    const topBtnAgentManager = document.getElementById('topBtnAgentManager');
    if (topBtnAgentManager) topBtnAgentManager.addEventListener('click', () => showNotification('Agent Manager opening...', 'info'));

    // ===== TREE SECTIONS (Collapse/Expand) =====
    document.querySelectorAll('.tree-section-header').forEach(header => {
        header.addEventListener('click', () => {
            const content = header.nextElementSibling;
            const chevron = header.querySelector('.chevron');
            const isCollapsed = header.getAttribute('data-collapsed') === 'true';
            
            if (isCollapsed) {
                content.classList.remove('collapsed');
                chevron.classList.remove('rotated');
                header.setAttribute('data-collapsed', 'false');
            } else {
                content.classList.add('collapsed');
                chevron.classList.add('rotated');
                header.setAttribute('data-collapsed', 'true');
            }
        });
    });

    // ===== EXPLORER FILE CLICK =====
    document.querySelectorAll('#fileTreeContent .tree-item').forEach(item => {
        item.addEventListener('click', () => {
            const filename = item.getAttribute('data-file');
            const type = item.getAttribute('data-type');
            if (type === 'folder') {
                const chev = item.querySelector('.chevron');
                const content = item.nextElementSibling;
                if (content && content.classList.contains('tree-folder-content')) {
                    if (content.style.display === 'none') {
                        content.style.display = 'block';
                        if (chev) chev.style.transform = 'rotate(90deg)';
                    } else {
                        content.style.display = 'none';
                        if (chev) chev.style.transform = 'rotate(0deg)';
                    }
                }
                return;
            }
            if (!fileStore.has(filename)) {
                fileStore.set(filename, { content: `# ${filename}\n`, language: getLangFromFilename(filename), unsaved: false });
            }
            createTab(filename);
        });
    });

    // ===== NEW FILE / FOLDER / REFRESH =====
    btnNewFile.addEventListener('click', () => {
        const name = prompt('Enter file name (e.g. folder/file.py):');
        if (!name) return;
        
        fetch('/api/workspace/file', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ path: name, content: '' })
        }).then(() => {
            fileStore.set(name, { content: '', language: getLangFromFilename(name), unsaved: false });
            if (typeof loadWorkspaceFiles === 'function') loadWorkspaceFiles();
            createTab(name);
            showNotification(`Created ${name}`, 'success');
        });
    });
    btnNewFolder.addEventListener('click', () => {
        const name = prompt('Enter folder name:');
        if (!name) return;
        
        fetch('/api/workspace/folder', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ path: name })
        }).then(() => {
            if (typeof loadWorkspaceFiles === 'function') loadWorkspaceFiles();
            showNotification(`Created folder ${name}`, 'success');
        });
    });
    btnRefresh.addEventListener('click', () => {
        gsap.to(btnRefresh, { rotation: '+=360', duration: 0.5, ease: 'power2.out' });
        if (typeof loadWorkspaceFiles === 'function') loadWorkspaceFiles();
        showNotification('Explorer refreshed', 'info');
    });
    if (btnCollapseAll) {
        btnCollapseAll.addEventListener('click', () => {
            document.querySelectorAll('.tree-section-header').forEach(h => {
                h.setAttribute('data-collapsed', 'true');
                const c = h.nextElementSibling;
                if (c) c.classList.add('collapsed');
                const chev = h.querySelector('.chevron');
                if (chev) chev.classList.add('rotated');
            });
        });
    }
    
    function addFileToTree(filename, type) {
        let container = document.getElementById('fileTreeContent');
        let displayName = filename;
        let paddingLeft = '12px';
        
        if (filename.includes('/')) {
            const parts = filename.split('/');
            displayName = parts[parts.length - 1];
            const folderName = parts.slice(0, -1).join('/');
            const folderItem = document.querySelector(`.tree-item[data-file="${folderName}"]`);
            if (folderItem && folderItem.nextElementSibling && folderItem.nextElementSibling.classList.contains('tree-folder-content')) {
                container = folderItem.nextElementSibling;
                paddingLeft = '28px';
            }
        }
        
        const existing = container.querySelector(`[data-file="${filename}"]`);
        if (existing) return;
        
        const item = document.createElement('div');
        item.className = 'tree-item indent';
        item.setAttribute('data-file', filename);
        item.setAttribute('data-type', type);
        item.setAttribute('draggable', 'true');
        item.style.paddingLeft = paddingLeft;
        
        if (type === 'folder') {
            item.style.paddingLeft = (parseInt(paddingLeft) - 6) + 'px';
            item.innerHTML = `<svg class="chevron" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="margin-right: 4px; transition: transform 0.1s;"><polyline points="6 9 12 15 18 9"></polyline></svg><svg class="folder-icon" width="16" height="16" viewBox="0 0 24 24" fill="#FFCA28"><path d="M10 4H4C2.9 4 2 4.9 2 6v12c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V8c0-1.1-.9-2-2-2h-8l-2-2z"/></svg> <span class="tree-filename">${displayName}</span>`;
            item.addEventListener('click', () => {
                const chev = item.querySelector('.chevron');
                const content = item.nextElementSibling;
                if (content && content.classList.contains('tree-folder-content')) {
                    if (content.style.display === 'none') {
                        content.style.display = 'block';
                        if (chev) chev.style.transform = 'rotate(90deg)';
                    } else {
                        content.style.display = 'none';
                        if (chev) chev.style.transform = 'rotate(0deg)';
                    }
                }
            });
            container.appendChild(item);
            
            const folderContent = document.createElement('div');
            folderContent.className = 'tree-folder-content';
            folderContent.style.display = 'none';
            container.appendChild(folderContent);
        } else {
            item.innerHTML = `${getFileIcon(filename)} <span class="tree-filename">${displayName}</span>`;
            item.addEventListener('click', () => {
                if (!fileStore.has(filename)) {
                    fileStore.set(filename, { content: '', language: getLangFromFilename(filename), unsaved: false });
                }
                createTab(filename);
            });
            container.appendChild(item);
        }     // Drag and drop listeners
        item.addEventListener('dragstart', (e) => {
            e.dataTransfer.setData('text/plain', filename);
            item.classList.add('dragging');
        });
        item.addEventListener('dragend', () => item.classList.remove('dragging'));
        if (type === 'folder') {
            item.addEventListener('dragover', (e) => { e.preventDefault(); item.classList.add('drag-over'); });
            item.addEventListener('dragleave', () => item.classList.remove('drag-over'));
            item.addEventListener('drop', (e) => {
                e.preventDefault(); item.classList.remove('drag-over');
                const droppedFile = e.dataTransfer.getData('text/plain');
                if (droppedFile !== filename) {
                    showNotification(`Moved ${droppedFile} to ${filename}`, 'success');
                    const draggedEl = document.querySelector(`.tree-item[data-file="${droppedFile}"]`);
                    if (draggedEl) {
                        item.parentNode.insertBefore(draggedEl, item.nextSibling);
                        draggedEl.style.paddingLeft = (parseInt(window.getComputedStyle(item).paddingLeft) + 12) + 'px';
                    }
                }
            });
        }
        
        container.appendChild(item);
    }
    
    // Add drag and drop to initial static tree items
    document.querySelectorAll('#fileTreeContent .tree-item').forEach(item => {
        item.setAttribute('draggable', 'true');
        const filename = item.getAttribute('data-file');
        const type = item.getAttribute('data-type');
        item.addEventListener('dragstart', (e) => { e.dataTransfer.setData('text/plain', filename); item.classList.add('dragging'); });
        item.addEventListener('dragend', () => item.classList.remove('dragging'));
        if (type === 'folder') {
            item.addEventListener('dragover', (e) => { e.preventDefault(); item.classList.add('drag-over'); });
            item.addEventListener('dragleave', () => item.classList.remove('drag-over'));
            item.addEventListener('drop', (e) => {
                e.preventDefault(); item.classList.remove('drag-over');
                const droppedFile = e.dataTransfer.getData('text/plain');
                if (droppedFile !== filename) {
                    showNotification(`Moved ${droppedFile} to ${filename}`, 'success');
                    const draggedEl = document.querySelector(`.tree-item[data-file="${droppedFile}"]`);
                    if (draggedEl) {
                        item.parentNode.insertBefore(draggedEl, item.nextSibling);
                        draggedEl.style.paddingLeft = (parseInt(window.getComputedStyle(item).paddingLeft) + 12) + 'px';
                    }
                }
            });
        }
    });

    // ===== EXPLORER CONTEXT MENU =====
    let ctxTargetFile = null;
    const expContextMenu = document.getElementById('explorerContextMenu');
    
    document.getElementById('fileTreeContent').addEventListener('contextmenu', (e) => {
        const item = e.target.closest('.tree-item');
        if (!item) return;
        e.preventDefault();
        e.stopPropagation();
        ctxTargetFile = item.getAttribute('data-file');
        expContextMenu.style.display = 'block';
        gsap.fromTo(expContextMenu, { opacity: 0, y: -5 }, { opacity: 1, y: 0, duration: 0.15, ease: 'power2.out' });
        expContextMenu.style.left = e.clientX + 'px';
        expContextMenu.style.top = e.clientY + 'px';
    });
    
    document.addEventListener('click', () => expContextMenu.style.display = 'none');
    
    document.querySelectorAll('#explorerContextMenu .context-menu-item').forEach(item => {
        item.addEventListener('click', () => {
            const action = item.getAttribute('data-action');
            if (action === 'expNewFile') btnNewFile.click();
            if (action === 'expNewFolder') btnNewFolder.click();
            if (action === 'expRename' && ctxTargetFile) {
                const el = document.querySelector(`.tree-item[data-file="${ctxTargetFile}"] .tree-filename`);
                if (el) {
                    const input = document.createElement('input');
                    input.className = 'inline-rename-input';
                    input.value = ctxTargetFile;
                    const oldHtml = el.innerHTML;
                    el.innerHTML = '';
                    el.appendChild(input);
                    input.focus();
                    input.select();
                    input.addEventListener('blur', () => el.innerHTML = input.value || oldHtml);
                    input.addEventListener('keydown', (e) => {
                        if (e.key === 'Enter') {
                            const newName = input.value.trim();
                            if (newName && newName !== ctxTargetFile) {
                                const parent = el.closest('.tree-item');
                                parent.setAttribute('data-file', newName);
                                el.innerHTML = newName;
                                showNotification(`Renamed ${ctxTargetFile} to ${newName}`, 'success');
                                if (fileStore.has(ctxTargetFile)) {
                                    const data = fileStore.get(ctxTargetFile);
                                    fileStore.set(newName, data);
                                    fileStore.delete(ctxTargetFile);
                                }
                            } else { el.innerHTML = ctxTargetFile; }
                        }
                        if (e.key === 'Escape') el.innerHTML = ctxTargetFile;
                    });
                }
            }
            if (action === 'expDelete' && ctxTargetFile) {
                const el = document.querySelector(`.tree-item[data-file="${ctxTargetFile}"]`);
                if (el) { el.remove(); showNotification(`Deleted ${ctxTargetFile}`, 'info'); }
            }
            if (action === 'expCopyPath') navigator.clipboard.writeText(`/home/autopilot/project/${ctxTargetFile}`);
            if (action === 'expCopyRelPath') navigator.clipboard.writeText(ctxTargetFile);
            if (action === 'expOpenTerminal') toggleBottomPanel(true);
        });
    });

    // ===== SETTINGS MODAL =====
    function toggleSettings(show) {
        isSettingsOpen = show;
        if (show) {
            actSettings.classList.add('active');
            settingsModal.showModal();
        } else {
            actSettings.classList.remove('active');
            settingsModal.close();
        }
    }
    closeSettingsBtn.addEventListener('click', () => toggleSettings(false));
    
    const btnSaveSettings = document.getElementById('btnSaveSettings');
    if (btnSaveSettings) {
        btnSaveSettings.addEventListener('click', () => toggleSettings(false));
    }

    // ===== THEME ENGINE =====
    themeSelect.addEventListener('change', (e) => {
        const theme = e.target.value;
        document.body.classList.remove('theme-light', 'theme-modern');
        if (theme === 'light') {
            document.body.classList.add('theme-light');
            if (editor) monaco.editor.setTheme('vs');
        } else if (theme === 'modern') {
            document.body.classList.add('theme-modern');
            if (editor) monaco.editor.setTheme('cursorDark');
        } else {
            if (editor) monaco.editor.setTheme('cursorDark');
        }
        showNotification(`Theme changed to ${theme}`, 'success');
    });
    
    // --- Font Size ---
    fontSizeInput.addEventListener('change', (e) => {
        const size = parseInt(e.target.value);
        if (editor && size >= 8 && size <= 32) editor.updateOptions({ fontSize: size });
    });
    
    // --- Word Wrap ---
    wordWrapSelect.addEventListener('change', (e) => {
        if (editor) editor.updateOptions({ wordWrap: e.target.value });
    });

    // ===== TOP MENU BAR (Dropdowns) =====
    const menuWrappers = document.querySelectorAll('.menu-item-wrapper');
    let isAnyMenuOpen = false;
    
    menuWrappers.forEach(wrapper => {
        const menuItem = wrapper.querySelector('.menu-item');
        const dropdown = wrapper.querySelector('.menu-dropdown');
        menuItem.addEventListener('click', (e) => {
            e.stopPropagation();
            const isOpen = wrapper.classList.contains('active');
            menuWrappers.forEach(w => w.classList.remove('active'));
            if (!isOpen) { 
                wrapper.classList.add('active'); 
                isAnyMenuOpen = true; 
                if (dropdown) gsap.fromTo(dropdown, { opacity: 0, y: -5 }, { opacity: 1, y: 0, duration: 0.15, ease: 'power2.out' });
            }
            else { isAnyMenuOpen = false; }
        });
        wrapper.addEventListener('mouseenter', () => {
            if (isAnyMenuOpen && !wrapper.classList.contains('active')) {
                menuWrappers.forEach(w => w.classList.remove('active'));
                wrapper.classList.add('active');
                if (dropdown) gsap.fromTo(dropdown, { opacity: 0, y: -5 }, { opacity: 1, y: 0, duration: 0.15, ease: 'power2.out' });
            }
        });
    });
    
    document.addEventListener('click', () => {
        if (isAnyMenuOpen) { menuWrappers.forEach(w => w.classList.remove('active')); isAnyMenuOpen = false; }
        contextMenu.style.display = 'none';
    });

    // ===== MENU ACTIONS =====
    document.querySelectorAll('.menu-dropdown-item').forEach(item => {
        item.addEventListener('click', (e) => {
            e.stopPropagation();
            menuWrappers.forEach(w => w.classList.remove('active'));
            isAnyMenuOpen = false;
            const action = item.getAttribute('data-action');
            executeAction(action);
        });
    });
    
    function executeAction(action) {
        switch (action) {
            case 'newFile': btnNewFile.click(); break;
            case 'newWindow': window.open(window.location.href, '_blank'); break;
            case 'save':
                if (fileStore.has(activeFile)) {
                    const f = fileStore.get(activeFile);
                    f.content = editor ? editor.getValue() : f.content;
                    
                    fetch('/api/workspace/file', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ path: activeFile, content: f.content })
                    }).then(res => res.json()).then(() => {
                        f.unsaved = false;
                        updateTabUnsaved(activeFile, false);
                        showNotification(`${activeFile} saved successfully`, 'success');
                    }).catch(err => {
                        showNotification(`Failed to save ${activeFile}`, 'error');
                        console.error(err);
                    });
                }
                break;
            case 'saveAll':
                fileStore.forEach((f, name) => { if (f.unsaved) { f.unsaved = false; updateTabUnsaved(name, false); }});
                showNotification('All files saved', 'success');
                break;
            case 'closeEditor': closeTab(activeFile); break;
            case 'closeAll': [...tabOrder].forEach(f => closeTab(f)); break;
            case 'undo': if (editor) editor.trigger('keyboard', 'undo', null); break;
            case 'redo': if (editor) editor.trigger('keyboard', 'redo', null); break;
            case 'cut': if (editor) editor.trigger('keyboard', 'editor.action.clipboardCutAction', null); break;
            case 'copy': if (editor) editor.trigger('keyboard', 'editor.action.clipboardCopyAction', null); break;
            case 'paste': if (editor) editor.trigger('keyboard', 'editor.action.clipboardPasteAction', null); break;
            case 'find': if (editor) editor.trigger('keyboard', 'actions.find', null); break;
            case 'replace': if (editor) editor.trigger('keyboard', 'editor.action.startFindReplaceAction', null); break;
            case 'findInFiles': switchActivityView('act-search'); break;
            case 'toggleComment': if (editor) editor.trigger('keyboard', 'editor.action.commentLine', null); break;
            case 'formatDoc': if (editor) editor.trigger('keyboard', 'editor.action.formatDocument', null); break;
            case 'selectAll': if (editor) editor.setSelection(editor.getModel().getFullModelRange()); break;
            case 'expandSelection': if (editor) editor.trigger('keyboard', 'editor.action.smartSelect.expand', null); break;
            case 'shrinkSelection': if (editor) editor.trigger('keyboard', 'editor.action.smartSelect.shrink', null); break;
            case 'copyLineUp': if (editor) editor.trigger('keyboard', 'editor.action.copyLinesUpAction', null); break;
            case 'copyLineDown': if (editor) editor.trigger('keyboard', 'editor.action.copyLinesDownAction', null); break;
            case 'moveLineUp': if (editor) editor.trigger('keyboard', 'editor.action.moveLinesUpAction', null); break;
            case 'moveLineDown': if (editor) editor.trigger('keyboard', 'editor.action.moveLinesDownAction', null); break;
            case 'addCursorAbove': if (editor) editor.trigger('keyboard', 'editor.action.insertCursorAbove', null); break;
            case 'addCursorBelow': if (editor) editor.trigger('keyboard', 'editor.action.insertCursorBelow', null); break;
            case 'commandPalette': if (editor) editor.trigger('keyboard', 'editor.action.quickCommand', null); break;
            case 'quickOpen': toggleCommandPalette(true, 'file'); break;
            case 'goToLine': toggleGoToLine(true); break;
            case 'goToSymbol': if (editor) editor.trigger('keyboard', 'editor.action.quickOutline', null); break;
            case 'goToDefinition': if (editor) editor.trigger('keyboard', 'editor.action.revealDefinition', null); break;
            case 'peekDefinition': if (editor) editor.trigger('keyboard', 'editor.action.peekDefinition', null); break;
            case 'toggleExplorer': switchActivityView('act-explorer'); break;
            case 'toggleSearch': switchActivityView('act-search'); break;
            case 'toggleSourceControl': switchActivityView('act-sourcecontrol'); break;
            case 'togglePanel': toggleBottomPanel(); break;
            case 'toggleSidebar':
                if (isLeftSidebarOpen) {
                    gsap.to(primarySidebar, { width: 0, duration: 0.2, ease: 'power2.inOut', onComplete: () => { primarySidebar.style.display = 'none'; }});
                    isLeftSidebarOpen = false;
                    [actExplorer, actSearch, actSourceControl].forEach(i => i.classList.remove('active'));
                } else { switchActivityView('act-explorer'); }
                if (editor) setTimeout(() => editor.layout(), 250);
                break;
            case 'toggleMinimap':
                if (editor) {
                    const current = editor.getOption(monaco.editor.EditorOption.minimap);
                    editor.updateOptions({ minimap: { enabled: !current.enabled }});
                }
                break;
            case 'toggleWordWrap':
                if (editor) {
                    const current = editor.getOption(monaco.editor.EditorOption.wordWrap);
                    editor.updateOptions({ wordWrap: current === 'off' ? 'on' : 'off' });
                }
                break;
            case 'zoomIn': if (editor) { const s = editor.getOption(monaco.editor.EditorOption.fontSize); editor.updateOptions({ fontSize: s + 1 }); } break;
            case 'zoomOut': if (editor) { const s = editor.getOption(monaco.editor.EditorOption.fontSize); editor.updateOptions({ fontSize: Math.max(8, s - 1) }); } break;
            case 'newTerminal': toggleBottomPanel(true); break;
            case 'startDebugging': case 'runWithout': showNotification('Debug server initializing...', 'info'); break;
            case 'toggleBreakpoint': if (editor) editor.trigger('keyboard', 'editor.debug.action.toggleBreakpoint', null); break;
            case 'about': showNotification('AutoPilot-ML IDE v1.0.0 — Built for high-performance ML engineering.', 'info'); break;
            case 'documentation': window.open('https://github.com/aishunp2005-cell/AutoPilot-ML', '_blank'); break;
            case 'welcome': showNotification('Welcome to AutoPilot-ML!', 'info'); break;
            case 'releaseNotes': showNotification('Version 1.0.0 — Initial release with full IDE experience.', 'info'); break;
            case 'toggleDevTools': showNotification('Press F12 to open browser DevTools.', 'info'); break;
        }
    }

    // ===== BOTTOM PANEL =====
    function toggleBottomPanel(forceOpen) {
        if (forceOpen === true || !isPanelOpen) {
            bottomPanel.style.display = 'flex';
            gsap.fromTo(bottomPanel, { height: 0, opacity: 0 }, { height: panelHeight, opacity: 1, duration: 0.3, ease: 'power2.out' });
            panelResizeHandle.style.display = 'block';
            isPanelOpen = true;
            if (editor) setTimeout(() => editor.layout(), 300);
            if (typeof fitAddon !== 'undefined' && fitAddon) setTimeout(() => fitAddon.fit(), 310);
        } else {
            gsap.to(bottomPanel, { height: 0, opacity: 0, duration: 0.2, ease: 'power2.in', onComplete: () => {
                bottomPanel.style.display = 'none';
                panelResizeHandle.style.display = 'none';
                isPanelOpen = false;
                if (editor) editor.layout();
            }});
        }
    }
    
    btnClosePanel.addEventListener('click', () => toggleBottomPanel());
    
    // Panel tab switching
    document.querySelectorAll('.panel-tab').forEach(tab => {
        tab.addEventListener('click', () => {
            document.querySelectorAll('.panel-tab').forEach(t => t.classList.remove('active'));
            document.querySelectorAll('.panel-view').forEach(v => v.classList.remove('active'));
            tab.classList.add('active');
            document.getElementById('panel-' + tab.getAttribute('data-panel')).classList.add('active');
            if (tab.getAttribute('data-panel') === 'terminal' && typeof fitAddon !== 'undefined' && fitAddon) {
                setTimeout(() => fitAddon.fit(), 10);
            }
        });
    });
    
    // ===== AI SIDEBAR TOGGLE =====
    const aiSidebarSling = document.getElementById('aiSidebarSling');
    if (aiSidebarSling) aiSidebarSling.addEventListener('click', () => toggleAiSidebar(true));

    function toggleAiSidebar(show) {
        if (show === undefined) show = !isAiSidebarOpen;
        isAiSidebarOpen = show;
        if (show) {
            if (aiSidebarSling) aiSidebarSling.style.display = 'none';
            aiSidebar.style.display = 'flex';
            aiSidebarResizeHandle.style.display = 'block';
            gsap.fromTo(aiSidebar, 
                { width: 0, opacity: 0 }, 
                { width: aiSidebarWidth, opacity: 1, duration: 0.25, ease: 'power2.out',
                  onUpdate: () => { if (editor) editor.layout(); }
                }
            );
        } else {
            gsap.to(aiSidebar, {
                width: 0, opacity: 0, duration: 0.2, ease: 'power2.in',
                onUpdate: () => { if (editor) editor.layout(); },
                onComplete: () => {
                    aiSidebar.style.display = 'none';
                    aiSidebarResizeHandle.style.display = 'none';
                    if (aiSidebarSling) aiSidebarSling.style.display = 'flex';
                }
            });
        }
    }
    if (topBtnToggleChat) topBtnToggleChat.addEventListener('click', () => toggleAiSidebar());
    if (btnCloseChat) btnCloseChat.addEventListener('click', () => toggleAiSidebar(false));

    // Panel & Sidebar Resize
    let isResizingPanel = false;
    let isResizingAiSidebar = false;

    panelResizeHandle.addEventListener('mousedown', (e) => { isResizingPanel = true; e.preventDefault(); });
    aiSidebarResizeHandle.addEventListener('mousedown', (e) => { isResizingAiSidebar = true; e.preventDefault(); });

    document.addEventListener('mousemove', (e) => {
        if (isResizingPanel) {
            const mainContent = document.getElementById('mainContent');
            const rect = mainContent.getBoundingClientRect();
            panelHeight = Math.max(100, Math.min(rect.height - 100, rect.bottom - e.clientY));
            bottomPanel.style.height = panelHeight + 'px';
            if (editor) editor.layout();
        } else if (isResizingAiSidebar) {
            const containerWidth = document.body.clientWidth;
            aiSidebarWidth = Math.max(250, Math.min(800, containerWidth - e.clientX));
            aiSidebar.style.width = aiSidebarWidth + 'px';
            if (editor) editor.layout();
        }
    });
    
    document.addEventListener('mouseup', () => { 
        isResizingPanel = false; 
        isResizingAiSidebar = false; 
    });
    
    // ===== SIDEBAR RESIZE =====
    const sidebarResizeHandle = document.getElementById('sidebarResizeHandle');
    let isResizingSidebar = false;
    let isResizingAiSidebar = false;
    
    if (sidebarResizeHandle) {
        sidebarResizeHandle.addEventListener('mousedown', (e) => { isResizingSidebar = true; e.preventDefault(); });
    }
    if (aiSidebarResizeHandle) {
        aiSidebarResizeHandle.addEventListener('mousedown', (e) => { isResizingAiSidebar = true; e.preventDefault(); });
    }
    
    document.addEventListener('mousemove', (e) => {
        if (isResizingAiSidebar && aiSidebar) {
            const newWidth = Math.max(250, Math.min(window.innerWidth * 0.6, window.innerWidth - e.clientX));
            aiSidebar.style.width = newWidth + 'px';
            aiSidebarWidth = newWidth;
            if (editor) editor.layout();
        }
        
        if (isResizingSidebar && primarySidebar) {
            const newWidth = Math.max(170, Math.min(window.innerWidth * 0.4, e.clientX - 48));
            primarySidebar.style.width = newWidth + 'px';
            if (editor) editor.layout();
        }
    });
    
    document.addEventListener('mouseup', () => { 
        isResizingSidebar = false; 
        isResizingAiSidebar = false;
    });

    // ===== GO TO LINE =====
    function toggleGoToLine(show) {
        if (show) {
            goToLineOverlay.classList.add('visible');
            gsap.fromTo(goToLineOverlay, { opacity: 0, y: -20 }, { opacity: 1, y: 0, duration: 0.2, ease: 'power2.out' });
            goToLineInput.value = '';
            goToLineInput.focus();
        } else {
            gsap.to(goToLineOverlay, { opacity: 0, y: -20, duration: 0.15, ease: 'power2.in', onComplete: () => {
                goToLineOverlay.classList.remove('visible');
            }});
            if (editor) editor.focus();
        }
    }
    goToLineInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
            const line = parseInt(goToLineInput.value);
            if (editor && !isNaN(line)) {
                editor.revealLineInCenter(line);
                editor.setPosition({ lineNumber: line, column: 1 });
                editor.focus();
            }
            toggleGoToLine(false);
        }
        if (e.key === 'Escape') toggleGoToLine(false);
    });

    // ===== COMMAND PALETTE / QUICK OPEN =====
    let paletteMode = 'command';
    function toggleCommandPalette(show, mode = 'command') {
        if (show) {
            paletteMode = mode;
            commandPaletteOverlay.classList.add('visible');
            gsap.fromTo(commandPaletteOverlay, { opacity: 0, y: -20 }, { opacity: 1, y: 0, duration: 0.2, ease: 'power2.out' });
            commandPaletteInput.value = mode === 'command' ? '>' : '';
            commandPaletteInput.placeholder = mode === 'command' ? 'Type a command...' : 'Search files by name...';
            commandPaletteInput.focus();
            populatePalette('');
        } else {
            gsap.to(commandPaletteOverlay, { opacity: 0, y: -20, duration: 0.15, ease: 'power2.in', onComplete: () => {
                commandPaletteOverlay.classList.remove('visible');
            }});
            if (editor) editor.focus();
        }
    }
    
    function populatePalette(query) {
        commandPaletteList.innerHTML = '';
        
        if (paletteMode === 'file') {
            const files = Array.from(document.querySelectorAll('#fileTreeContent .tree-item[data-type="file"]'));
            files.forEach(f => {
                const name = f.getAttribute('data-file');
                if (query && !name.toLowerCase().includes(query.toLowerCase())) return;
                const item = document.createElement('div');
                item.className = 'command-palette-item';
                item.innerHTML = `${getFileIcon(name)} <span style="margin-left:8px;">${name}</span>`;
                item.addEventListener('click', () => {
                    toggleCommandPalette(false);
                    if (!fileStore.has(name)) fileStore.set(name, { content: `# ${name}\n`, language: getLangFromFilename(name), unsaved: false });
                    createTab(name);
                });
                commandPaletteList.appendChild(item);
            });
        } else {
            const commands = [
                { name: 'Toggle Terminal', shortcut: 'Ctrl+J', action: 'togglePanel' },
                { name: 'Toggle Sidebar', shortcut: 'Ctrl+B', action: 'toggleSidebar' },
                { name: 'Toggle Explorer', shortcut: 'Ctrl+Shift+E', action: 'toggleExplorer' },
                { name: 'Toggle Minimap', shortcut: '', action: 'toggleMinimap' },
                { name: 'Toggle Word Wrap', shortcut: 'Alt+Z', action: 'toggleWordWrap' },
                { name: 'Format Document', shortcut: 'Shift+Alt+F', action: 'formatDoc' },
                { name: 'Go to Line...', shortcut: 'Ctrl+G', action: 'goToLine' },
                { name: 'Find in Files', shortcut: 'Ctrl+Shift+F', action: 'findInFiles' },
                { name: 'New File', shortcut: 'Ctrl+N', action: 'newFile' },
                { name: 'Save', shortcut: 'Ctrl+S', action: 'save' },
                { name: 'Save All', shortcut: '', action: 'saveAll' },
                { name: 'Close Editor', shortcut: 'Ctrl+W', action: 'closeEditor' },
                { name: 'Zoom In', shortcut: 'Ctrl+=', action: 'zoomIn' },
                { name: 'Zoom Out', shortcut: 'Ctrl+-', action: 'zoomOut' },
                { name: 'Toggle Comment', shortcut: 'Ctrl+/', action: 'toggleComment' },
                { name: 'About AutoPilot-ML', shortcut: '', action: 'about' },
            ];
            const q = query.replace(/^>/, '').trim().toLowerCase();
            commands.filter(c => !q || c.name.toLowerCase().includes(q)).forEach(cmd => {
                const item = document.createElement('div');
                item.className = 'command-palette-item';
                item.innerHTML = `<span>${cmd.name}</span><span class="shortcut">${cmd.shortcut}</span>`;
                item.addEventListener('click', () => { toggleCommandPalette(false); executeAction(cmd.action); });
                commandPaletteList.appendChild(item);
            });
        }
    }
    
    commandPaletteInput.addEventListener('input', () => populatePalette(commandPaletteInput.value));
    commandPaletteInput.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') toggleCommandPalette(false);
        if (e.key === 'Enter') {
            const first = commandPaletteList.querySelector('.command-palette-item');
            if (first) first.click();
        }
    });

    // ===== CONTEXT MENU =====
    function showContextMenu(x, y) {
        contextMenu.style.display = 'block';
        gsap.fromTo(contextMenu, { opacity: 0, y: -5 }, { opacity: 1, y: 0, duration: 0.15, ease: 'power2.out' });
        contextMenu.style.left = Math.min(x, window.innerWidth - 240) + 'px';
        contextMenu.style.top = Math.min(y, window.innerHeight - 300) + 'px';
    }
    document.querySelectorAll('.context-menu-item').forEach(item => {
        item.addEventListener('click', () => {
            contextMenu.style.display = 'none';
            const action = item.getAttribute('data-action');
            if (action === 'ctxCut') executeAction('cut');
            else if (action === 'ctxCopy') executeAction('copy');
            else if (action === 'ctxPaste') executeAction('paste');
            else if (action === 'ctxFormat') executeAction('formatDoc');
            else if (action === 'ctxRename') { if (editor) editor.trigger('keyboard', 'editor.action.rename', null); }
            else if (action === 'ctxGoToDef') executeAction('goToDefinition');
            else if (action === 'ctxPeekDef') executeAction('peekDefinition');
            else if (action === 'ctxCommandPalette') executeAction('commandPalette');
            else if (action === 'ctxFindRefs') { if (editor) editor.trigger('keyboard', 'editor.action.goToReferences', null); }
        });
    });

    // ===== CMD+K INLINE EDITOR =====
    let cmdKWidget = null;
    function toggleCmdK(show) {
        isCmdKOpen = show;
        if (show) {
            if (editor) {
                cmdKMenu.style.position = 'relative';
                cmdKMenu.style.transform = 'none';
                cmdKMenu.style.top = 'auto';
                cmdKMenu.style.left = 'auto';
                cmdKMenu.style.width = '600px';
                
                if (!cmdKWidget) {
                    cmdKWidget = {
                        getId: function() { return 'cmd.k.widget'; },
                        getDomNode: function() { return cmdKMenu; },
                        getPosition: function() {
                            return {
                                position: editor.getPosition(),
                                preference: [monaco.editor.ContentWidgetPositionPreference.BELOW, monaco.editor.ContentWidgetPositionPreference.ABOVE]
                            };
                        }
                    };
                    editor.addContentWidget(cmdKWidget);
                }
            } else {
                cmdKMenu.style.position = 'absolute';
                cmdKMenu.style.top = '20%';
                cmdKMenu.style.left = '50%';
                cmdKMenu.style.transform = 'translateX(-50%) scale(0.95)';
            }
            gsap.to(cmdKMenu, { opacity: 1, scale: 1, y: 0, duration: 0.15, ease: 'power2.out', pointerEvents: 'auto' });
            cmdKInput.focus();
        } else {
            gsap.to(cmdKMenu, { opacity: 0, scale: 0.95, duration: 0.1, ease: 'power2.in', pointerEvents: 'none', onComplete: () => {
                if (editor && cmdKWidget) {
                    editor.removeContentWidget(cmdKWidget);
                    cmdKWidget = null;
                }
            }});
            cmdKInput.value = '';
            if (editor) editor.focus();
        }
    }
    cmdKInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
            const text = cmdKInput.value.trim();
            if (text) { toggleCmdK(false); addMessage(`Inline Request: ${text}`, 'user'); startBuild(text); }
        }
        if (e.key === 'Escape') toggleCmdK(false);
    });

    // ===== GLOBAL KEYBOARD SHORTCUTS =====
    document.addEventListener('keydown', (e) => {
        const ctrl = e.ctrlKey || e.metaKey;
        
        if (ctrl && e.key === 'k') { e.preventDefault(); toggleCmdK(true); }
        if (e.key === 'Escape') {
            if (isCmdKOpen) toggleCmdK(false);
            if (goToLineOverlay.classList.contains('visible')) toggleGoToLine(false);
            if (commandPaletteOverlay.classList.contains('visible')) toggleCommandPalette(false);
        }
        if (ctrl && e.key === 'g') { e.preventDefault(); toggleGoToLine(true); }
        if (ctrl && e.key === 'j') { e.preventDefault(); toggleBottomPanel(); }
        if (ctrl && e.key === 'b') { e.preventDefault(); executeAction('toggleSidebar'); }
        if (ctrl && e.key === 'p' && !e.shiftKey) { e.preventDefault(); toggleCommandPalette(true, 'file'); }
        if (ctrl && e.shiftKey && e.key === 'P') { e.preventDefault(); toggleCommandPalette(true, 'command'); }
        if (ctrl && e.key === 's') { e.preventDefault(); executeAction('save'); }
        if (ctrl && e.key === 'w') { e.preventDefault(); closeTab(activeFile); }
        if (ctrl && e.key === 'n') { e.preventDefault(); btnNewFile.click(); }
        if (ctrl && e.key === 'l') { e.preventDefault(); toggleAiSidebar(); }
        if (ctrl && e.shiftKey && e.key === 'E') { e.preventDefault(); switchActivityView('act-explorer'); }
        if (ctrl && e.shiftKey && e.key === 'F') { e.preventDefault(); switchActivityView('act-search'); }
        if (ctrl && e.shiftKey && e.key === 'G') { e.preventDefault(); switchActivityView('act-sourcecontrol'); }
    });

    // ===== CHAT SYSTEM & MENTIONS =====
    const mentionsDropdown = document.getElementById('mentionsDropdown');
    const mentionsList = document.getElementById('mentionsList');
    const mentionedFiles = document.getElementById('mentionedFiles');
    const mentionedContexts = new Set();
    
    userInput.addEventListener('input', function(e) {
        this.style.height = 'auto';
        this.style.height = (this.scrollHeight) + 'px';
        if (this.value === '') this.style.height = '36px';
        
        // Mentions logic
        const val = this.value;
        const cursorMatch = val.slice(0, this.selectionStart).match(/@([\w-]*)$/);
        
        if (cursorMatch) {
            const query = cursorMatch[1].toLowerCase();
            const files = Array.from(document.querySelectorAll('#fileTreeContent .tree-item[data-type="file"]')).map(el => el.getAttribute('data-file'));
            
            mentionsList.innerHTML = '';
            let count = 0;
            files.forEach(f => {
                if (f.toLowerCase().includes(query)) {
                    const div = document.createElement('div');
                    div.className = 'mentions-item';
                    div.innerHTML = `${getFileIcon(f)} ${f}`;
                    div.addEventListener('click', () => addMention(f, cursorMatch[0]));
                    mentionsList.appendChild(div);
                    count++;
                }
            });
            
            if (count > 0) {
                if (mentionsDropdown.style.display !== 'block') {
                    mentionsDropdown.style.display = 'block';
                    gsap.fromTo(mentionsDropdown, { opacity: 0, y: 5 }, { opacity: 1, y: 0, duration: 0.15, ease: 'power2.out' });
                }
            } else {
                mentionsDropdown.style.display = 'none';
            }
        } else {
            mentionsDropdown.style.display = 'none';
        }
    });

    const btnAddFile = document.getElementById('btnAddFile');
    const contextChip = document.getElementById('contextChip');
    const modelSelect = document.getElementById('modelSelect');
    const fileUploader = document.getElementById('fileUploader');

    if (btnAddFile && fileUploader) {
        btnAddFile.addEventListener('click', () => {
            fileUploader.click();
        });

        fileUploader.addEventListener('change', (e) => {
            if (e.target.files.length > 0) {
                const file = e.target.files[0];
                addMention(file.name, ""); 
                showNotification(`Attached ${file.name} to context`, 'info');
                fileUploader.value = ''; // Reset
            }
        });
    }

    if (contextChip) {
        contextChip.addEventListener('click', () => {
            if (!userInput.value.endsWith('@')) {
                userInput.value += (userInput.value && !userInput.value.endsWith(' ') ? ' @' : '@');
            }
            userInput.focus();
            userInput.dispatchEvent(new Event('input'));
        });
    }

    if (modelSelect) {
        modelSelect.addEventListener('change', (e) => {
            showNotification(`Model switched to ${e.target.options[e.target.selectedIndex].text}`, 'info');
        });
    }

    function addMention(filename, replaceStr) {
        if (!mentionedContexts.has(filename)) {
            mentionedContexts.add(filename);
            const chip = document.createElement('div');
            chip.className = 'attachment';
            chip.innerHTML = `
                <div class="attachment-media">${getFileIcon(filename)}</div>
                <div class="attachment-content">
                    <div class="attachment-title">${filename}</div>
                    <div class="attachment-description">Workspace File</div>
                </div>
                <div class="attachment-actions">
                    <div class="attachment-action chip-close">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line></svg>
                    </div>
                </div>
            `;
            chip.querySelector('.chip-close').addEventListener('click', () => {
                mentionedContexts.delete(filename);
                chip.remove();
                if (mentionedContexts.size === 0) mentionedFiles.style.display = 'none';
            });
            mentionedFiles.appendChild(chip);
            mentionedFiles.className = 'attachment-group';
            mentionedFiles.style.display = 'flex';
        }
        
        const pos = userInput.selectionStart;
        const text = userInput.value;
        const newText = text.slice(0, pos - replaceStr.length) + text.slice(pos);
        userInput.value = newText;
        mentionsDropdown.style.display = 'none';
        userInput.focus();
    }

    // ===== MESSAGE SCROLLER LOGIC =====
    const btnScrollToBottom = document.getElementById('btnScrollToBottom');
    
    function isNearBottom() {
        return chatContainer.scrollHeight - chatContainer.scrollTop - chatContainer.clientHeight < 50;
    }
    
    function scrollToBottomIfNeeded(force = false) {
        if (force || isNearBottom()) {
            gsap.to(chatContainer, { scrollTop: chatContainer.scrollHeight, duration: 0.3, ease: 'power2.out' });
        }
    }
    
    chatContainer.addEventListener('scroll', () => {
        if (isNearBottom()) {
            btnScrollToBottom.classList.remove('visible');
        } else {
            btnScrollToBottom.classList.add('visible');
        }
    });
    
    btnScrollToBottom.addEventListener('click', () => {
        gsap.to(chatContainer, { scrollTop: chatContainer.scrollHeight, duration: 0.4, ease: 'power2.out' });
    });

    function addMessage(text, sender, isCodeBlock = false) {
        const msgDiv = document.createElement('div');
        msgDiv.className = 'message-root';
        msgDiv.setAttribute('data-align', sender === 'user' ? 'end' : 'start');
        
        const bubbleClass = sender === 'user' ? 'message-bubble user' : 'message-bubble assistant';
        
        let bubbleInner = '';
        if (isCodeBlock) {
            bubbleInner = `
                <div class="code-block-root">
                    <div class="code-block-header">
                        <div class="code-block-title">
                            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m18 16 4-4-4-4"></path><path d="m6 8-4 4 4 4"></path><path d="m14.5 4-5 16"></path></svg>
                            <span class="code-block-filename">python</span>
                        </div>
                        <div class="code-block-actions">
                            <button class="code-block-action-btn" title="Copy">
                                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect width="14" height="14" x="8" y="8" rx="2" ry="2"></rect><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"></path></svg>
                            </button>
                            <button class="code-block-action-btn" onclick="applyCode(this)" title="Apply to Editor">
                                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="20 6 9 17 4 12"></polyline></svg>
                                Apply
                            </button>
                        </div>
                    </div>
                    <div class="code-block-content" data-raw="${encodeURIComponent(text)}">
                        <pre class="code-block-pre"><code class="code-block-code">${text.replace(/</g, "&lt;").replace(/>/g, "&gt;")}</code></pre>
                    </div>
                </div>`;
        } else {
            bubbleInner = text;
        }
        
        let avatarHtml = '';
        if (sender !== 'user') {
            avatarHtml = `<div class="message-avatar">AI</div>`;
        }

        msgDiv.innerHTML = `
            ${avatarHtml}
            <div class="${bubbleClass}">
                <div class="message-parts">${bubbleInner}</div>
            </div>
        `;
        
        chatContent.appendChild(msgDiv);
        gsap.to(msgDiv, { opacity: 1, y: 0, duration: 0.4, ease: 'back.out(1.2)' });
        scrollToBottomIfNeeded(sender === 'user');
    }

    // ===== DIFF REVIEW OVERLAY =====
    const diffOverlay = document.getElementById('diffOverlay');
    const diffContent = document.getElementById('diffContent');
    const diffAccept = document.getElementById('diffAccept');
    const diffReject = document.getElementById('diffReject');
    let pendingApplyCode = null;
    
    window.applyCode = function(btn) {
        const contentNode = btn.closest('.code-block-root').querySelector('.code-block-content');
        const rawHtml = contentNode.getAttribute('data-raw');
        const content = rawHtml ? decodeURIComponent(rawHtml) : contentNode.innerText;
        
        if (editor) {
            pendingApplyCode = content;
            const currentCode = editor.getValue();
            
            // Simple visual diff generation
            diffContent.innerHTML = '';
            const oldLines = currentCode.split('\n');
            const newLines = content.split('\n');
            
            // If it's a huge rewrite, just show the new lines as additions
            let diffHtml = '';
            if (oldLines.length < 5 && newLines.length > 5) {
                newLines.forEach(l => diffHtml += `<div class="diff-line added">+ ${l.replace(/</g, '&lt;')}</div>`);
            } else {
                // Fake a contextual diff for the demo
                diffHtml += `<div class="diff-line removed">- # Old implementation</div>`;
                newLines.forEach(l => diffHtml += `<div class="diff-line added">+ ${l.replace(/</g, '&lt;')}</div>`);
            }
            
            diffContent.innerHTML = diffHtml;
            diffOverlay.style.display = 'flex';
            gsap.fromTo(diffOverlay, { opacity: 0 }, { opacity: 1, duration: 0.2, ease: 'power2.out' });
        }
    };
    
    diffAccept.addEventListener('click', () => {
        if (editor && pendingApplyCode) {
            editor.executeEdits('apply', [{ range: editor.getModel().getFullModelRange(), text: pendingApplyCode }]);
            gsap.fromTo(monacoContainer, { boxShadow: 'inset 0 0 20px rgba(46,160,67,0.4)' }, { boxShadow: 'inset 0 0 0px rgba(46,160,67,0)', duration: 1 });
            showNotification('Changes accepted and applied', 'success');
        }
        diffOverlay.style.display = 'none';
    });
    
    diffReject.addEventListener('click', () => {
        pendingApplyCode = null;
        diffOverlay.style.display = 'none';
        showNotification('Changes rejected', 'info');
    });

    // ===== WEBSOCKET BUILD =====
    function startBuild(request, mode) {
        userInput.value = '';
        userInput.style.height = '36px';
        sendBtn.disabled = true;
        
        // Add typing marker first
        const markerWrapper = document.createElement('div');
        markerWrapper.className = 'message-scroller-item';
        markerWrapper.setAttribute('data-scroll-anchor', 'false');
        
        const typingMarker = document.createElement('div');
        typingMarker.className = 'marker';
        typingMarker.innerHTML = `<div class="marker-content shimmer"><span style="font-weight: 500;">AutoPilot</span> is thinking...</div>`;
        
        markerWrapper.appendChild(typingMarker);
        chatContent.appendChild(markerWrapper);
        scrollToBottomIfNeeded(true);
        
        // Add AI response message with avatar + bubble
        const msgDiv = document.createElement('div');
        msgDiv.className = 'message';
        msgDiv.innerHTML = `
            <div class="msg-avatar"><div class="avatar ai-av">AP</div></div>
            <div class="msg-content" style="width: 100%;">
                <details class="chain-of-thought" id="reasoning-block" open style="display:none;">
                    <summary class="cot-header">
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="cot-icon"><path d="M12 5a3 3 0 1 0-5.997.125 4 4 0 0 0-2.526 5.77 4 4 0 0 0 .556 6.588A4 4 0 1 0 12 18Z"></path><path d="M12 5a3 3 0 1 1 5.997.125 4 4 0 0 1 2.526 5.77 4 4 0 0 1-.556 6.588A4 4 0 1 1 12 18Z"></path><path d="M15 13a4.5 4.5 0 0 1-3-4 4.5 4.5 0 0 1-3 4"></path><path d="M17.599 6.5a3 3 0 0 0 .399-1.375"></path><path d="M6.002 6.5A3 3 0 0 1 5.603 5.125"></path><path d="M11.8 12a1 1 0 0 0-1.6 0"></path></svg>
                        <span class="cot-title shimmer" id="reasoning-title">Thinking...</span>
                        <svg class="cot-chevron" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"></polyline></svg>
                    </summary>
                    <div class="cot-content" id="reasoning-content"></div>
                </details>
                <div class="loader">
                    <div class="bar1"></div><div class="bar2"></div><div class="bar3"></div><div class="bar4"></div>
                    <div class="bar5"></div><div class="bar6"></div><div class="bar7"></div><div class="bar8"></div>
                    <div class="bar9"></div><div class="bar10"></div><div class="bar11"></div><div class="bar12"></div>
                </div>
                <div class="bubble muted full-width content-bubble" style="display: none;">
                    <div class="bubble-content content-body"></div>
                </div>
            </div>
        `;
        const msgWrapper = document.createElement('div');
        msgWrapper.className = 'message-scroller-item';
        msgWrapper.setAttribute('data-scroll-anchor', 'false');
        
        msgWrapper.appendChild(msgDiv);
        chatContent.appendChild(msgWrapper);
        gsap.to(msgDiv, { opacity: 1, y: 0, duration: 0.4, ease: 'back.out(1.2)' });
        scrollToBottomIfNeeded(true);
        
        const reasoningBlock = msgDiv.querySelector('#reasoning-block');
        const reasoningTitle = msgDiv.querySelector('#reasoning-title');
        const reasoningContent = msgDiv.querySelector('#reasoning-content');
        const skeletonNode = msgDiv.querySelector('.loader');
        const contentBubble = msgDiv.querySelector('.content-bubble');
        const contentBody = msgDiv.querySelector('.content-body');
        
        let isFirstChunk = true;
        
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const wsUrl = `${protocol}//${window.location.host}/ws/build/${clientId}`;
        const socket = new WebSocket(wsUrl);
        
        const payload = JSON.stringify({ user_request: request, mode: mode });
        socket.onopen = () => socket.send(payload);
        
        socket.onmessage = (event) => {
            const data = event.data;
            
            // Clear loader and show content bubble on first text-based message
            if (isFirstChunk && !data.startsWith('FILE_') && !data.startsWith('STATUS:')) {
                if (skeletonNode) skeletonNode.style.display = 'none';
                if (contentBubble) contentBubble.style.display = 'block';
                // Find and remove the typing marker wrapper securely
                const tMarker = document.querySelector('.marker-content.shimmer');
                if (tMarker && tMarker.closest('.message-scroller-item')) {
                    tMarker.closest('.message-scroller-item').remove();
                }
                isFirstChunk = false;
            }
            
            if (data.startsWith('ERROR:')) {
                if (reasoningTitle) {
                    reasoningTitle.innerHTML = 'Error occurred';
                    reasoningTitle.classList.remove('shimmer');
                }
                contentBody.innerHTML += `<div style="color: var(--color-error); margin-top: 8px;">Error: ${data}</div>`;
                sendBtn.disabled = false; socket.close();
            } else if (data.startsWith('PLAN_READY|')) {
                if (reasoningTitle) {
                    reasoningTitle.innerHTML = 'Thought process finished';
                    reasoningTitle.classList.remove('shimmer');
                    if (reasoningBlock) reasoningBlock.removeAttribute('open');
                }
                contentBody.innerHTML += '<div style="margin-top: 8px;">Plan Ready! (Auto-approving for preview demo)</div>';
                socket.send('APPROVE');
            } else if (data.startsWith('SUCCESS|')) {
                if (reasoningTitle) {
                    reasoningTitle.innerHTML = 'Thought process finished';
                    reasoningTitle.classList.remove('shimmer');
                    if (reasoningBlock) reasoningBlock.removeAttribute('open');
                }
                const zipFile = data.split('|')[1];
                let linkHtml = '<div style="margin-top: 8px;">Pipeline completed successfully.</div>';
                if (zipFile) linkHtml += `<br><a href="/downloads/${zipFile}" download style="color: var(--accent); text-decoration: underline;">Download App Bundle</a>`;
                contentBody.innerHTML += linkHtml;
                showNotification('Build completed successfully!', 'success');
                setTimeout(() => { appPreview.src = '/preview/index.html?t=' + Date.now(); }, 1000);
                sendBtn.disabled = false; socket.close();
            } else if (data.startsWith('FILE_CREATE|')) {
                const filename = data.split('|')[1];
                
                if (reasoningBlock) reasoningBlock.style.display = 'block';
                if (reasoningContent) {
                    reasoningContent.innerHTML += `
                        <div class="cot-step active">
                            <div class="cot-step-icon-wrapper"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"></circle></svg><div class="cot-step-line"></div></div>
                            <div class="cot-step-content">
                                <div class="cot-step-label">Creating <b>${filename}</b></div>
                            </div>
                        </div>
                    `;
                }
                if (skeletonNode) skeletonNode.style.display = 'none';
                
                if (!fileStore.has(filename)) {
                    fileStore.set(filename, { content: '', language: getLangFromFilename(filename), unsaved: true });
                    addFileToTree(filename, 'file');
                }
                createTab(filename);
                if (editor) editor.setValue('');
                scrollToBottomIfNeeded();
            } else if (data.startsWith('FILE_STREAM|')) {
                const parts = data.split('|');
                const filename = parts[1];
                const chunk = parts.slice(2).join('|');
                
                if (skeletonNode) skeletonNode.style.display = 'none';
                
                if (editor) {
                    const val = editor.getValue();
                    editor.setValue(val + chunk);
                    editor.revealLine(editor.getModel().getLineCount());
                }
            } else if (data.startsWith('STATUS:')) {
                const statusMsg = data.substring(7).trim();
                if (reasoningBlock) reasoningBlock.style.display = 'block';
                
                // Mark previous steps complete
                if (reasoningContent) {
                    const prevStep = reasoningContent.querySelector('.cot-step.active:last-child');
                    if (prevStep) {
                        prevStep.classList.remove('active');
                        prevStep.classList.add('complete');
                    }
                    
                    reasoningContent.innerHTML += `
                        <div class="cot-step active">
                            <div class="cot-step-icon-wrapper"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"></circle></svg><div class="cot-step-line"></div></div>
                            <div class="cot-step-content">
                                <div class="cot-step-label">${statusMsg}</div>
                            </div>
                        </div>
                    `;
                }
            } else {
                if (reasoningTitle) reasoningTitle.innerHTML = 'Thinking...';
                
                if (data.includes('def ') || data.includes('import ') || data.includes('class ')) {
                    contentBody.innerHTML += `
                        <div class="code-block-wrapper" style="margin-top: 10px;">
                            <div class="code-block-header">
                                <span>python</span>
                                <button class="btn-apply" onclick="applyCode(this)">
                                    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="20 6 9 17 4 12"></polyline></svg>
                                    Apply
                                </button>
                            </div>
                            <div class="code-block-content" style="white-space: pre-wrap;" data-raw="${encodeURIComponent(data)}">${data.replace(/</g, "&lt;").replace(/>/g, "&gt;")}</div>
                        </div>`;
                } else {
                    // Replace newlines with <br> to format text correctly as it streams
                    contentBody.innerHTML += data.replace(/\n/g, '<br>') + ' ';
                }
                // Smooth scroll chat on stream only if near bottom
                scrollToBottomIfNeeded();
            }
        };
        socket.onclose = () => { sendBtn.disabled = false; };
    }
    
    sendBtn.addEventListener('click', () => {
        const text = userInput.value.trim();
        const modeSelect = document.getElementById('chatModeSelector');
        const mode = modeSelect ? modeSelect.value : 'agent';
        if (text) { addMessage(text, 'user'); startBuild(text, mode); }
    });
    userInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendBtn.click(); }
    });

    // ===== PREVIEW TAB =====
    document.getElementById('tab-preview').addEventListener('click', () => switchToFile('preview'));

    // ===== WORKSPACE LOADING =====
    window.loadWorkspaceFiles = async function() {
        const container = document.getElementById('fileTreeContent');
        if (!container) return;
        
        container.innerHTML = '<div style="padding: 12px; color: var(--text-secondary); font-size: 12px; font-style: italic;">Loading workspace...</div>';
        
        try {
            const res = await fetch('/api/workspace/files');
            if (!res.ok) throw new Error('Failed to fetch files');
            const data = await res.json();
            
            container.innerHTML = '';
            
            function renderNode(node, parentEl, level) {
                const item = document.createElement('div');
                item.className = 'tree-item indent';
                item.setAttribute('data-file', node.path);
                item.setAttribute('data-type', node.type);
                
                const paddingLeft = 12 + (level * 16);
                item.style.paddingLeft = paddingLeft + 'px';
                
                if (node.type === 'folder') {
                    item.style.paddingLeft = (paddingLeft - 6) + 'px';
                    item.innerHTML = `<svg class="chevron" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="margin-right: 4px; transition: transform 0.1s;"><polyline points="6 9 12 15 18 9"></polyline></svg><svg class="folder-icon" width="16" height="16" viewBox="0 0 24 24" fill="#FFCA28"><path d="M10 4H4C2.9 4 2 4.9 2 6v12c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V8c0-1.1-.9-2-2-2h-8l-2-2z"/></svg> <span class="tree-filename">${node.name}</span>`;
                    parentEl.appendChild(item);
                    
                    const folderContent = document.createElement('div');
                    folderContent.className = 'tree-folder-content';
                    folderContent.style.display = 'none'; // Collapsed by default
                    parentEl.appendChild(folderContent);
                    
                    item.addEventListener('click', () => {
                        const chev = item.querySelector('.chevron');
                        if (folderContent.style.display === 'none') {
                            folderContent.style.display = 'block';
                            if (chev) chev.style.transform = 'rotate(90deg)';
                        } else {
                            folderContent.style.display = 'none';
                            if (chev) chev.style.transform = 'rotate(0deg)';
                        }
                    });
                    
                    if (node.children) {
                        node.children.forEach(child => renderNode(child, folderContent, level + 1));
                    }
                } else {
                    item.innerHTML = `${getFileIcon(node.name)} <span class="tree-filename">${node.name}</span>`;
                    item.addEventListener('click', async () => {
                        if (!fileStore.has(node.path)) {
                            try {
                                const fRes = await fetch('/api/workspace/file?path=' + encodeURIComponent(node.path));
                                if (fRes.ok) {
                                    const fData = await fRes.json();
                                    fileStore.set(node.path, { content: fData.content, language: getLangFromFilename(node.name), unsaved: false });
                                } else {
                                    showNotification('Failed to load file', 'error');
                                    return;
                                }
                            } catch (e) {
                                showNotification('Error loading file', 'error');
                                return;
                            }
                        }
                        createTab(node.path);
                    });
                    parentEl.appendChild(item);
                }
            }
            
            data.tree.forEach(node => renderNode(node, container, 0));
            
        } catch (err) {
            container.innerHTML = '<div style="padding: 12px; color: var(--color-error); font-size: 12px;">Failed to load workspace.</div>';
            console.error(err);
        }
    }

    async function loadModels() {
        const modelSelect = document.getElementById('modelSelect');
        if (!modelSelect) return;
        try {
            const res = await fetch('/api/models');
            if (res.ok) {
                const data = await res.json();
                if (data.models && data.models.length > 0) {
                    modelSelect.innerHTML = '';
                    data.models.forEach(m => {
                        const opt = document.createElement('option');
                        opt.value = m.id;
                        opt.textContent = m.name;
                        modelSelect.appendChild(opt);
                    });
                }
            }
        } catch (e) {
            console.error('Failed to load models', e);
        }
    }

    // ===== TERMINAL INTEGRATION (XTERM.JS) =====
    let term = null;
    let fitAddon = null;
    let terminalSocket = null;

    function initTerminal() {
        if (term) return; // Already initialized

        term = new Terminal({
            theme: {
                background: '#1e1e1e', // match editor/sidebar
                foreground: '#cccccc',
                cursor: '#ffffff'
            },
            fontFamily: "'JetBrains Mono', 'Fira Code', monospace",
            fontSize: 13,
            cursorBlink: true
        });
        
        fitAddon = new FitAddon.FitAddon();
        term.loadAddon(fitAddon);
        
        term.open(terminalContainer);
        fitAddon.fit();
        
        // Connect to WebSocket
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        terminalSocket = new WebSocket(`${protocol}//${window.location.host}/ws/terminal`);
        
        terminalSocket.onopen = () => {
            console.log('Terminal connected');
        };
        
        terminalSocket.onmessage = (event) => {
            term.write(event.data);
        };
        
        term.onData((data) => {
            if (terminalSocket.readyState === WebSocket.OPEN) {
                terminalSocket.send(data);
            }
        });
        
        // Handle window resize
        window.addEventListener('resize', () => {
            if (fitAddon) fitAddon.fit();
        });
    }

    // Initialize when terminal panel is shown (or immediately if it's default)
    initTerminal(); // Since terminal is default active panel

    // ===== INITIAL STATE =====
    loadWorkspaceFiles();
    updateOpenEditors();
    loadModels();
});
