import * as vscode from 'vscode';
import { DiffManager } from './diffManager';
import * as fs from 'fs';

export class ChatPanel {
    public static currentPanels: ChatPanel[] = [];
    public static readonly viewType = 'autopilotMLChatPanel';

    private readonly _panel: vscode.WebviewPanel;
    private readonly _extensionUri: vscode.Uri;
    private _disposables: vscode.Disposable[] = [];

    public static createOrShow(extensionUri: vscode.Uri) {
        const column = vscode.window.activeTextEditor
            ? vscode.window.activeTextEditor.viewColumn
            : undefined;

        // If we want a new chat, we always create a new panel (tab)
        const panel = vscode.window.createWebviewPanel(
            ChatPanel.viewType,
            'AutoPilot-ML: Agent Chat',
            column || vscode.ViewColumn.One,
            {
                enableScripts: true,
                localResourceRoots: [extensionUri],
                retainContextWhenHidden: true
            }
        );

        ChatPanel.currentPanels.push(new ChatPanel(panel, extensionUri));
    }

    private constructor(panel: vscode.WebviewPanel, extensionUri: vscode.Uri) {
        this._panel = panel;
        this._extensionUri = extensionUri;

        // Set the webview's initial html content
        this._update();

        // Listen for when the panel is disposed
        // This happens when the user closes the panel or when the panel is closed programmatically
        this._panel.onDidDispose(() => this.dispose(), null, this._disposables);

        // Handle messages from the webview
        this._panel.webview.onDidReceiveMessage(
            async data => {
                switch (data.type) {
                    case 'sendPrompt':
                        console.log("Received prompt from webview:", data.text);
                        // If it's the first message, we could update the tab title
                        if (data.text) {
                            const title = data.text.substring(0, 20) + (data.text.length > 20 ? '...' : '');
                            this._panel.title = title;
                        }
                        break;
                    case 'getFiles':
                        {
                            try {
                                const files = await vscode.workspace.findFiles('**/*', '{node_modules/**,.git/**,**/*.pyc,__pycache__/**,out/**,dist/**}');
                                const fileNames = files.map(f => vscode.workspace.asRelativePath(f));
                                this._panel.webview.postMessage({ type: 'fileList', files: fileNames });
                            } catch (err) {
                                console.error("Error fetching files:", err);
                            }
                            break;
                        }
                    case 'getSkills':
                        {
                            const skills = ['/run_eval', '/generate_dataset', '/test', '/build', '/ask'];
                            this._panel.webview.postMessage({ type: 'skillList', skills: skills });
                            return;
                        }
                    case 'applyDiff':
                        {
                            const activeEditor = vscode.window.activeTextEditor;
                            if (activeEditor) {
                                DiffManager.getInstance().applyDiff(activeEditor, data.startLine, data.endLine, data.newLines);
                            } else {
                                vscode.window.showWarningMessage('No active editor to apply diff.');
                            }
                            return;
                        }
                    case 'runTerminalCommand':
                        {
                            let terminal = vscode.window.terminals.find(t => t.name === 'AutoPilot-ML');
                            if (!terminal) {
                                terminal = vscode.window.createTerminal('AutoPilot-ML');
                            }
                            terminal.show(true);
                            terminal.sendText(data.command);
                            return;
                        }
                    case 'showError':
                        {
                            vscode.window.showErrorMessage(data.message);
                            return;
                        }
                }
            },
            null,
            this._disposables
        );
    }

    public dispose() {
        ChatPanel.currentPanels = ChatPanel.currentPanels.filter(p => p !== this);
        this._panel.dispose();

        while (this._disposables.length) {
            const x = this._disposables.pop();
            if (x) {
                x.dispose();
            }
        }
    }

    private _update() {
        const webview = this._panel.webview;
        
        const scriptUri = webview.asWebviewUri(vscode.Uri.joinPath(this._extensionUri, 'media', 'chat.js'));
        const styleUri = webview.asWebviewUri(vscode.Uri.joinPath(this._extensionUri, 'media', 'chat.css'));
        const htmlUri = vscode.Uri.joinPath(this._extensionUri, 'media', 'chat.html');
        const codiconUri = webview.asWebviewUri(vscode.Uri.joinPath(this._extensionUri, 'node_modules', '@vscode', 'codicons', 'dist', 'codicon.css'));
        
        let htmlContent = fs.readFileSync(htmlUri.fsPath, 'utf8');
        
        // Inject script and style into the HTML content
        htmlContent = htmlContent.replace('<!-- SCRIPT_URI -->', scriptUri.toString());
        htmlContent = htmlContent.replace('<!-- STYLE_URI -->', styleUri.toString());
        htmlContent = htmlContent.replace('<!-- CODICON_URI -->', codiconUri.toString());

        // In a WebviewPanel (which is a chat session), we are NOT in the empty state
        // We inject a variable to let chat.js know to start in active mode or let it transition
        htmlContent = htmlContent.replace('<!-- INITIAL_STATE -->', '<script>window.isEditorTab = true;</script>');

        this._panel.webview.html = htmlContent;
    }
}
