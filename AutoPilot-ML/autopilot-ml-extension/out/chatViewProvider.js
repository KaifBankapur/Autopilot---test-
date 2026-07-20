"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.AutoPilotChatViewProvider = void 0;
const vscode = require("vscode");
const diffManager_1 = require("./diffManager");
class AutoPilotChatViewProvider {
    _extensionUri;
    static viewType = 'autopilotMLChatView';
    _view;
    constructor(_extensionUri) {
        this._extensionUri = _extensionUri;
    }
    resolveWebviewView(webviewView, context, _token) {
        this._view = webviewView;
        webviewView.webview.options = {
            enableScripts: true,
            localResourceRoots: [
                this._extensionUri
            ]
        };
        webviewView.webview.html = this._getHtmlForWebview(webviewView.webview);
        // Handle messages from the webview
        webviewView.webview.onDidReceiveMessage(async (data) => {
            switch (data.type) {
                case 'sendPrompt':
                    console.log("Received prompt from webview:", data.text);
                    break;
                case 'getFiles':
                    {
                        try {
                            const files = await vscode.workspace.findFiles('**/*', '{node_modules/**,.git/**,**/*.pyc,__pycache__/**,out/**,dist/**}');
                            const fileNames = files.map(f => vscode.workspace.asRelativePath(f));
                            webviewView.webview.postMessage({ type: 'fileList', files: fileNames });
                        }
                        catch (err) {
                            console.error("Error fetching files:", err);
                        }
                        break;
                    }
                case 'getSkills':
                    {
                        // In a real implementation, we could fetch these dynamically from the backend
                        const skills = ['/run_eval', '/generate_dataset', '/test', '/build', '/ask'];
                        webviewView.webview.postMessage({ type: 'skillList', skills: skills });
                        break;
                    }
                case 'applyDiff':
                    {
                        const activeEditor = vscode.window.activeTextEditor;
                        if (activeEditor) {
                            diffManager_1.DiffManager.getInstance().applyDiff(activeEditor, data.startLine, data.endLine, data.newLines);
                        }
                        else {
                            vscode.window.showWarningMessage('No active editor to apply diff.');
                        }
                        break;
                    }
                case 'runTerminalCommand':
                    {
                        // Check if we already have an AutoPilot terminal
                        let terminal = vscode.window.terminals.find(t => t.name === 'AutoPilot-ML');
                        if (!terminal) {
                            terminal = vscode.window.createTerminal('AutoPilot-ML');
                        }
                        terminal.show(true); // show but don't steal focus
                        terminal.sendText(data.command);
                        break;
                    }
                case 'showError':
                    {
                        vscode.window.showErrorMessage(data.message);
                        break;
                    }
            }
        });
    }
    _getHtmlForWebview(webview) {
        const scriptUri = webview.asWebviewUri(vscode.Uri.joinPath(this._extensionUri, 'media', 'chat.js'));
        const styleUri = webview.asWebviewUri(vscode.Uri.joinPath(this._extensionUri, 'media', 'chat.css'));
        const htmlUri = vscode.Uri.joinPath(this._extensionUri, 'media', 'chat.html');
        const codiconUri = webview.asWebviewUri(vscode.Uri.joinPath(this._extensionUri, 'node_modules', '@vscode', 'codicons', 'dist', 'codicon.css'));
        // We will read the HTML file from disk to inject the script/style URIs
        const fs = require('fs');
        let htmlContent = fs.readFileSync(htmlUri.fsPath, 'utf8');
        // Inject script and style into the HTML content
        htmlContent = htmlContent.replace('<!-- SCRIPT_URI -->', scriptUri.toString());
        htmlContent = htmlContent.replace('<!-- STYLE_URI -->', styleUri.toString());
        htmlContent = htmlContent.replace('<!-- CODICON_URI -->', codiconUri.toString());
        htmlContent = htmlContent.replace('<!-- INITIAL_STATE -->', '<script>window.isEditorTab = false;</script>');
        return htmlContent;
    }
}
exports.AutoPilotChatViewProvider = AutoPilotChatViewProvider;
//# sourceMappingURL=chatViewProvider.js.map