"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.activate = activate;
exports.deactivate = deactivate;
const vscode = require("vscode");
const chatViewProvider_1 = require("./chatViewProvider");
const chatPanel_1 = require("./chatPanel");
const importExtensions_1 = require("./importExtensions");
const diffManager_1 = require("./diffManager");
const diffCodeLensProvider_1 = require("./diffCodeLensProvider");
function activate(context) {
    console.log('AutoPilot-ML extension is now active.');
    // Prompt to import extensions from VS Code
    (0, importExtensions_1.promptToImportExtensions)(context);
    // Register Diff CodeLens Provider
    const diffCodeLensProvider = new diffCodeLensProvider_1.DiffCodeLensProvider();
    context.subscriptions.push(vscode.languages.registerCodeLensProvider({ scheme: 'file' }, diffCodeLensProvider));
    // Register Diff Commands
    context.subscriptions.push(vscode.commands.registerCommand('autopilotML.acceptDiff', async (diffId) => {
        await diffManager_1.DiffManager.getInstance().acceptDiff(diffId);
    }), vscode.commands.registerCommand('autopilotML.rejectDiff', async (diffId) => {
        await diffManager_1.DiffManager.getInstance().rejectDiff(diffId);
    }));
    const provider = new chatViewProvider_1.AutoPilotChatViewProvider(context.extensionUri);
    context.subscriptions.push(vscode.window.registerWebviewViewProvider(chatViewProvider_1.AutoPilotChatViewProvider.viewType, provider));
    context.subscriptions.push(vscode.commands.registerCommand('autopilotML.newChat', () => {
        chatPanel_1.ChatPanel.createOrShow(context.extensionUri);
    }));
    context.subscriptions.push(vscode.commands.registerCommand('autopilotML.history', () => {
        vscode.window.showInformationMessage('Chat History clicked (TODO: Implement history picker)');
    }));
    context.subscriptions.push(vscode.commands.registerCommand('autopilotML.toggleLayout', () => {
        vscode.window.showInformationMessage('Toggle Layout clicked (TODO: Implement layout switch)');
    }));
    context.subscriptions.push(vscode.commands.registerCommand('autopilotML.overflow', () => {
        vscode.window.showInformationMessage('More Actions clicked');
    }));
}
function deactivate() { }
//# sourceMappingURL=extension.js.map