const vscode = acquireVsCodeApi();

// Generate a random client ID for this session
const clientId = Math.random().toString(36).substring(2, 15);
let ws = null;
let currentBotMessageRaw = "";
let reconnectDelay = 1000;
let connectionStatusEl = null;

function updateConnectionStatus(status) {
    if (!connectionStatusEl) {
        connectionStatusEl = document.createElement('div');
        connectionStatusEl.id = 'ws-status-banner';
        connectionStatusEl.style.cssText = 'padding: 4px; text-align: center; font-size: 12px; width: 100%; position: absolute; top: 0; left: 0; z-index: 100; font-family: sans-serif; transition: opacity 0.3s;';
        document.body.appendChild(connectionStatusEl);
    }
    if (status === 'connected') {
        connectionStatusEl.textContent = 'Connected';
        connectionStatusEl.style.backgroundColor = '#16825D';
        connectionStatusEl.style.color = 'white';
        setTimeout(() => { connectionStatusEl.style.opacity = '0'; }, 2000);
    } else if (status === 'disconnected') {
        connectionStatusEl.style.opacity = '1';
        connectionStatusEl.textContent = 'Disconnected';
        connectionStatusEl.style.backgroundColor = '#d32f2f';
        connectionStatusEl.style.color = 'white';
    } else if (status.startsWith('reconnecting')) {
        connectionStatusEl.style.opacity = '1';
        connectionStatusEl.textContent = status;
        connectionStatusEl.style.backgroundColor = '#f57c00';
        connectionStatusEl.style.color = 'white';
    }
}

function renderMarkdown(raw) {
    const parts = raw.split(/(```[\s\S]*?(?:```|$))/);
    let html = '';
    
    for (let i = 0; i < parts.length; i++) {
        if (i % 2 === 0) {
            // Text part
            html += escapeHtml(parts[i]).replace(/\n/g, '<br>');
        } else {
            // Code block part
            let block = parts[i];
            let isClosed = block.endsWith('```') && block.length > 3;
            let content = block.substring(3, isClosed ? block.length - 3 : block.length);
            
            let firstNewline = content.indexOf('\n');
            let lang = '';
            let code = content;
            if (firstNewline !== -1) {
                lang = content.substring(0, firstNewline).trim();
                code = content.substring(firstNewline + 1);
            }
            
            let displayCode = escapeHtml(code);
            let encodedCode = encodeURIComponent(code);
            
            let buttonHtml = '';
            if (isClosed) {
                buttonHtml = `<button class="apply-diff-btn" data-code="${encodedCode}" style="padding:4px 8px; background:#007acc; color:white; border:none; border-radius:3px; cursor:pointer; font-size:12px;">Apply to Editor</button>`;
            }
            
            html += `<div class="code-block" style="background:#1e1e1e; border:1px solid #333; border-radius:4px; margin:8px 0; overflow:hidden;">
                <div class="code-header" style="display:flex; justify-content:space-between; align-items:center; background:#2d2d2d; padding:4px 8px; border-bottom:1px solid #333; font-size:12px; color:#ccc;">
                    <span>${escapeHtml(lang) || 'code'}</span>
                    ${buttonHtml}
                </div>
                <pre style="margin:0; padding:8px; overflow-x:auto;"><code>${displayCode}</code></pre>
            </div>`;
        }
    }
    return html;
}

function connectWebSocket() {
    ws = new WebSocket(`ws://127.0.0.1:8000/ws/build/${clientId}`);

    ws.onopen = () => {
        console.log("Connected to AutoPilot-ML backend");
        reconnectDelay = 1000;
        updateConnectionStatus('connected');
    };

    ws.onmessage = (event) => {
        const msg = event.data;
        
        if (msg.startsWith("LLM_STREAM|")) {
            const chunk = msg.substring(11);
            if (!currentBotMessageNode) {
                currentBotMessageNode = addMessage("AutoPilot-ML:", "bot-msg", "");
                currentBotMessageRaw = "";
            }
            currentBotMessageRaw += chunk;
            currentBotMessageNode.innerHTML = `<strong>AutoPilot-ML:</strong><br>${renderMarkdown(currentBotMessageRaw)}`;
            
            // Wire applyDiff Buttons
            currentBotMessageNode.querySelectorAll('.apply-diff-btn').forEach(btn => {
                btn.onclick = (e) => {
                    const codeContent = decodeURIComponent(e.target.dataset.code);
                    vscode.postMessage({ type: 'applyDiff', newLines: codeContent.split('\\n') });
                };
            });
            scrollToBottom();
        } 
        else if (msg.startsWith("PLAN_READY|")) {
            const planMarkdown = msg.substring(11);
            if (!currentBotMessageNode) {
                currentBotMessageNode = addMessage("AutoPilot-ML:", "bot-msg", "");
            }
            currentBotMessageNode.innerHTML += "<br><strong>Plan Ready:</strong><br>" + renderMarkdown(planMarkdown);
            scrollToBottom();
            
            setTimeout(() => {
                ws.send("APPROVE");
                addMessage("System", "system-msg", "Plan approved. Proceeding...");
            }, 1000);
        }
        else if (msg.startsWith("SUCCESS|")) {
            currentBotMessageNode = null;
        }
        else {
            if (!currentBotMessageNode) {
                currentBotMessageNode = addMessage("AutoPilot-ML:", "bot-msg", "");
                currentBotMessageRaw = "";
            }
            currentBotMessageRaw += `\n*${msg}*\n`;
            currentBotMessageNode.innerHTML = `<strong>AutoPilot-ML:</strong><br>${renderMarkdown(currentBotMessageRaw)}`;
            scrollToBottom();
        }
    };

    ws.onclose = () => {
        let delayInSecs = (reconnectDelay / 1000).toFixed(1);
        console.log(`WebSocket disconnected. Reconnecting in ${delayInSecs}s...`);
        updateConnectionStatus(`Reconnecting in ${delayInSecs}s...`);
        
        if (currentBotMessageNode && currentBotMessageRaw) {
            currentBotMessageRaw += "\n\n*[Connection lost mid-stream]*";
            currentBotMessageNode.innerHTML = `<strong>AutoPilot-ML:</strong><br>${renderMarkdown(currentBotMessageRaw)}`;
            currentBotMessageNode = null;
        }

        setTimeout(connectWebSocket, reconnectDelay);
        
        reconnectDelay = Math.min(reconnectDelay * 2, 30000);
        reconnectDelay += Math.floor(Math.random() * 500); // jitter
    };

    ws.onerror = (err) => {
        console.error("WebSocket error:", err);
    };
}

// Initial connection
connectWebSocket();

// DOM Elements
const inputEl = document.getElementById('chat-input');
const historyEl = document.getElementById('chat-history');
const emptyStateEl = document.getElementById('chat-container');

if (window.isEditorTab) {
    emptyStateEl.classList.remove('empty');
}
const attachBtn = document.getElementById('attach-btn');
const fileInput = document.getElementById('file-input');
const micBtn = document.getElementById('mic-btn');
const attachmentsContainer = document.getElementById('attachments-container');
const contextMenu = document.getElementById('context-menu');

let attachments = [];
let availableFiles = [];
let availableSkills = ['/test', '/build', '/run_eval', '/generate_dataset'];
let contextMode = null; // '@' or '/'

// Messaging from VS Code Extension
window.addEventListener('message', event => {
    const message = event.data;
    switch (message.type) {
        case 'fileList':
            availableFiles = message.files;
            if (contextMode === '@') showContextMenu(availableFiles, '@');
            break;
        case 'skillList':
            availableSkills = message.skills;
            if (contextMode === '/') showContextMenu(availableSkills, '/');
            break;
    }
});

function addMessage(sender, className, text) {
    const msgDiv = document.createElement('div');
    msgDiv.className = `message ${className}`;
    msgDiv.innerHTML = `<strong>${sender}</strong><br>${escapeHtml(text).replace(/\n/g, '<br>')}`;
    historyEl.appendChild(msgDiv);
    scrollToBottom();
    return msgDiv; 
}

function scrollToBottom() {
    historyEl.scrollTop = historyEl.scrollHeight;
}

function escapeHtml(unsafe) {
    return (unsafe || "").toString()
         .replace(/&/g, "&amp;")
         .replace(/</g, "&lt;")
         .replace(/>/g, "&gt;")
         .replace(/"/g, "&quot;")
         .replace(/'/g, "&#039;");
}

function sendMessage() {
    const text = inputEl.value.trim();
    if (!text && attachments.length === 0) return;

    if (emptyStateEl && emptyStateEl.classList.contains('empty')) {
        emptyStateEl.classList.remove('empty');
    }

    // Show in UI
    let msgText = text;
    if (attachments.length > 0) {
        msgText += `\n[Attached: ${attachments.map(a => a.filename).join(', ')}]`;
    }
    addMessage("You", "user-msg", msgText);
    
    // Send via Websocket to Python backend
    if (ws && ws.readyState === WebSocket.OPEN) {
        currentBotMessageNode = null; // Reset for new reply
        const modeValue = currentMode;
        const modelValue = currentModel;
        const payload = JSON.stringify({ 
            user_request: text, 
            mode: modeValue, 
            model: modelValue,
            attachments: attachments
        });
        ws.send(payload);
    } else {
        addMessage("System", "system-msg", "Error: Not connected to backend.");
    }

    inputEl.value = '';
    attachments = [];
    renderAttachments();
    hideContextMenu();
}

// Fetch models on load
fetch('http://127.0.0.1:8000/api/models')
    .then(response => response.json())
    .then(data => {
        const modelDropdown = document.getElementById('model-dropdown');
        modelDropdown.innerHTML = '';
        if (data.models && data.models.length > 0) {
            data.models.forEach((m, idx) => {
                if (idx === 0) {
                    currentModel = m.id;
                    document.getElementById('model-selector-label').textContent = m.name;
                }
                const item = document.createElement('div');
                item.className = 'dropdown-item' + (idx === 0 ? ' selected' : '');
                item.dataset.value = m.id;
                item.innerHTML = `<span class="dropdown-label">${m.name}</span>`;
                modelDropdown.appendChild(item);
            });
            setupModelDropdown();
        } else {
            document.getElementById('model-selector-label').textContent = 'No models';
        }
    })
    .catch(err => {
        console.warn('Backend API failed, trying Ollama directly...', err);
        fetch('http://127.0.0.1:11434/api/tags')
            .then(res => res.json())
            .then(data => {
                const modelDropdown = document.getElementById('model-dropdown');
                modelDropdown.innerHTML = '';
                if (data.models && data.models.length > 0) {
                    data.models.forEach((m, idx) => {
                        if (idx === 0) {
                            currentModel = m.name;
                            document.getElementById('model-selector-label').textContent = m.name;
                        }
                        const item = document.createElement('div');
                        item.className = 'dropdown-item' + (idx === 0 ? ' selected' : '');
                        item.dataset.value = m.name;
                        item.innerHTML = `<span class="dropdown-label">${m.name}</span>`;
                        modelDropdown.appendChild(item);
                    });
                    setupModelDropdown();
                } else {
                    document.getElementById('model-selector-label').textContent = 'No models';
                }
            })
            .catch(ollamaErr => {
                console.error('Failed to fetch from Ollama:', ollamaErr);
                document.getElementById('model-selector-label').textContent = 'Offline';
            });
    });

// Attachment logic
attachBtn.addEventListener('click', () => {
    fileInput.click();
});

fileInput.addEventListener('change', (e) => {
    const files = e.target.files;
    for(let i=0; i<files.length; i++) {
        const file = files[i];
        const reader = new FileReader();
        reader.onload = (ev) => {
            attachments.push({
                filename: file.name,
                content: ev.target.result
            });
            renderAttachments();
        };
        reader.readAsDataURL(file); // Or readAsText if we only want text
    }
    fileInput.value = '';
});

function renderAttachments() {
    attachmentsContainer.innerHTML = '';
    attachments.forEach((att, idx) => {
        const chip = document.createElement('div');
        chip.className = 'attachment-chip';
        chip.innerHTML = `${att.filename} <span class="remove-btn" data-idx="${idx}">x</span>`;
        attachmentsContainer.appendChild(chip);
    });
    
    document.querySelectorAll('.remove-btn').forEach(btn => {
        btn.addEventListener('click', (e) => {
            const idx = parseInt(e.target.getAttribute('data-idx'));
            attachments.splice(idx, 1);
            renderAttachments();
        });
    });
}

// Mic logic (Web Speech API)
let recognition = null;
if ('webkitSpeechRecognition' in window) {
    recognition = new webkitSpeechRecognition();
    recognition.continuous = false;
    recognition.interimResults = false;
    
    recognition.onstart = () => {
        micBtn.classList.add('active');
    };
    
    recognition.onresult = (event) => {
        const text = event.results[0][0].transcript;
        inputEl.value += (inputEl.value ? ' ' : '') + text;
    };
    
    recognition.onerror = (event) => {
        console.error("Speech recognition error", event.error);
    };
    
    recognition.onend = () => {
        micBtn.classList.remove('active');
    };
}

micBtn.addEventListener('click', () => {
    if (recognition) {
        if (micBtn.classList.contains('active')) {
            recognition.stop();
        } else {
            recognition.start();
        }
    } else {
        // Send to extension host instead of silent alert
        vscode.postMessage({
            type: 'showError',
            message: 'Web Speech API is stripped from this Electron build. To enable dictation, we must route audio to a local Whisper model on the backend.'
        });
    }
});

// Context Menu Logic
function showContextMenu(items, prefix) {
    contextMenu.innerHTML = '';
    const query = getContextQuery(prefix);
    
    const filtered = items.filter(item => item.toLowerCase().includes(query.toLowerCase())).slice(0, 10);
    
    if (filtered.length === 0) {
        hideContextMenu();
        return;
    }
    
    filtered.forEach(item => {
        const div = document.createElement('div');
        div.className = 'context-item';
        div.textContent = item;
        div.addEventListener('click', () => {
            insertContextItem(prefix, item);
        });
        contextMenu.appendChild(div);
    });
    
    contextMenu.classList.remove('hidden');
}

function hideContextMenu() {
    contextMenu.classList.add('hidden');
    contextMode = null;
}

function getContextQuery(prefix) {
    const val = inputEl.value;
    const cursor = inputEl.selectionStart;
    const textBefore = val.substring(0, cursor);
    const lastPrefixIndex = textBefore.lastIndexOf(prefix);
    if (lastPrefixIndex === -1) return '';
    return textBefore.substring(lastPrefixIndex + 1);
}

function insertContextItem(prefix, item) {
    const val = inputEl.value;
    const cursor = inputEl.selectionStart;
    const textBefore = val.substring(0, cursor);
    const textAfter = val.substring(cursor);
    
    const lastPrefixIndex = textBefore.lastIndexOf(prefix);
    const newTextBefore = textBefore.substring(0, lastPrefixIndex) + prefix + item + ' ';
    
    inputEl.value = newTextBefore + textAfter;
    inputEl.focus();
    inputEl.selectionStart = newTextBefore.length;
    inputEl.selectionEnd = newTextBefore.length;
    hideContextMenu();
}

inputEl.addEventListener('input', (e) => {
    const val = inputEl.value;
    const cursor = inputEl.selectionStart;
    const textBefore = val.substring(0, cursor);
    
    // Check for @
    const lastAt = textBefore.lastIndexOf('@');
    const lastSlash = textBefore.lastIndexOf('/');
    const lastSpace = textBefore.lastIndexOf(' ');
    
    if (lastAt !== -1 && lastAt > lastSpace) {
        contextMode = '@';
        vscode.postMessage({ type: 'getFiles' });
        // showContextMenu will be called when files return
    } else if (lastSlash !== -1 && lastSlash > lastSpace) {
        contextMode = '/';
        showContextMenu(availableSkills, '/'); // Using local static list for skills
    } else {
        hideContextMenu();
    }
});

inputEl.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
        if (!contextMenu.classList.contains('hidden')) {
            e.preventDefault();
            // Just grab first item for now
            const firstItem = contextMenu.querySelector('.context-item');
            if (firstItem) firstItem.click();
        } else {
            e.preventDefault();
            sendMessage();
        }
    }
});

// Custom mode selector logic
const modeSelectorPill = document.getElementById('mode-selector');
const customDropdown = document.getElementById('custom-dropdown');
let currentMode = 'agent';
let currentModel = '';

modeSelectorPill.addEventListener('click', (e) => {
    e.stopPropagation();
    customDropdown.classList.toggle('hidden');
    const modelDropdown = document.getElementById('model-dropdown');
    if(modelDropdown) modelDropdown.classList.add('hidden');
    
    // Auto-adjust dropdown direction based on screen space
    const rect = modeSelectorPill.getBoundingClientRect();
    const spaceBelow = window.innerHeight - rect.bottom;
    const dropdownHeight = 200; // Approximate max height of dropdown

    if (spaceBelow < dropdownHeight && rect.top > dropdownHeight) {
        // Open upwards if not enough space below but enough space above
        customDropdown.style.bottom = '100%';
        customDropdown.style.top = 'auto';
        customDropdown.style.marginBottom = '8px';
        customDropdown.style.marginTop = '0';
    } else {
        // Open downwards by default
        customDropdown.style.top = '100%';
        customDropdown.style.bottom = 'auto';
        customDropdown.style.marginTop = '8px';
        customDropdown.style.marginBottom = '0';
    }
});

document.addEventListener('click', () => {
    if (!customDropdown.classList.contains('hidden')) {
        customDropdown.classList.add('hidden');
    }
});

customDropdown.querySelectorAll('.dropdown-item').forEach(item => {
    item.addEventListener('click', (e) => {
        // remove selected class and hidden check from all
        customDropdown.querySelectorAll('.dropdown-item').forEach(i => {
            i.classList.remove('selected');
            i.querySelector('.dropdown-check').classList.add('hidden');
        });
        
        // add to current
        item.classList.add('selected');
        item.querySelector('.dropdown-check').classList.remove('hidden');
        
        currentMode = item.dataset.value;
        const svgEl = item.querySelector('.dropdown-item-left svg');
        const codiconEl = item.querySelector('.dropdown-item-left .codicon');
        const iconHTML = svgEl ? svgEl.outerHTML : (codiconEl ? `<span class="${codiconEl.className}"></span>` : '');
        const label = item.querySelector('.dropdown-label').textContent;
        
        // Remove existing icon (first element child)
        const currentIcon = modeSelectorPill.firstElementChild;
        if (currentIcon && (currentIcon.tagName === 'svg' || currentIcon.tagName === 'SPAN')) {
            currentIcon.remove();
        }
        
        // Insert new icon at the beginning
        modeSelectorPill.insertAdjacentHTML('afterbegin', iconHTML);
        
        // Ensure margin-right on new icon
        const newIcon = modeSelectorPill.firstElementChild;
        if (newIcon) {
            newIcon.style.marginRight = '4px';
            newIcon.style.flexShrink = '0';
        }
        
        document.getElementById('mode-selector-label').textContent = label;
    });
});

// Custom model selector logic
const modelSelectorPill = document.getElementById('model-selector-pill');
const modelDropdown = document.getElementById('model-dropdown');

modelSelectorPill.addEventListener('click', (e) => {
    e.stopPropagation();
    modelDropdown.classList.toggle('hidden');
    customDropdown.classList.add('hidden');
    
    // Auto-adjust dropdown direction based on screen space
    const rect = modelSelectorPill.getBoundingClientRect();
    const spaceBelow = window.innerHeight - rect.bottom;
    const dropdownHeight = 200; // Approximate max height of dropdown

    if (spaceBelow < dropdownHeight && rect.top > dropdownHeight) {
        // Open upwards if not enough space below but enough space above
        modelDropdown.style.bottom = '100%';
        modelDropdown.style.top = 'auto';
        modelDropdown.style.marginBottom = '8px';
        modelDropdown.style.marginTop = '0';
    } else {
        // Open downwards by default
        modelDropdown.style.top = '100%';
        modelDropdown.style.bottom = 'auto';
        modelDropdown.style.marginTop = '8px';
        modelDropdown.style.marginBottom = '0';
    }
});

// Send button logic
const sendBtn = document.getElementById('send-btn');
if (sendBtn) {
    sendBtn.addEventListener('click', () => {
        sendMessage();
    });
}

document.addEventListener('click', () => {
    if (!modelDropdown.classList.contains('hidden')) {
        modelDropdown.classList.add('hidden');
    }
});

function setupModelDropdown() {
    modelDropdown.querySelectorAll('.dropdown-item').forEach(item => {
        item.addEventListener('click', (e) => {
            modelDropdown.querySelectorAll('.dropdown-item').forEach(i => {
                i.classList.remove('selected');
            });
            item.classList.add('selected');
            currentModel = item.dataset.value;
            document.getElementById('model-selector-label').textContent = item.textContent.trim();
        });
    });
}
