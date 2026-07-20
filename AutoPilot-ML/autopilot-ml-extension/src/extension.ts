import * as vscode from 'vscode';
import { AutoPilotChatViewProvider } from './chatViewProvider';
import { ChatPanel } from './chatPanel';
import { promptToImportExtensions } from './importExtensions';
import { DiffManager } from './diffManager';
import { DiffCodeLensProvider } from './diffCodeLensProvider';

export function activate(context: vscode.ExtensionContext) {
    console.log('AutoPilot-ML extension is now active.');
    
    // Prompt to import extensions from VS Code
    promptToImportExtensions(context);

    // Register Diff CodeLens Provider
    const diffCodeLensProvider = new DiffCodeLensProvider();
    context.subscriptions.push(
        vscode.languages.registerCodeLensProvider({ scheme: 'file' }, diffCodeLensProvider)
    );

    // Register Diff Commands
    context.subscriptions.push(
        vscode.commands.registerCommand('autopilotML.acceptDiff', async (diffId: string) => {
            await DiffManager.getInstance().acceptDiff(diffId);
        }),
        vscode.commands.registerCommand('autopilotML.rejectDiff', async (diffId: string) => {
            await DiffManager.getInstance().rejectDiff(diffId);
        })
    );

    const provider = new AutoPilotChatViewProvider(context.extensionUri);

    context.subscriptions.push(
        vscode.window.registerWebviewViewProvider(AutoPilotChatViewProvider.viewType, provider)
    );

    context.subscriptions.push(
        vscode.commands.registerCommand('autopilotML.newChat', () => {
            ChatPanel.createOrShow(context.extensionUri);
        })
    );

    context.subscriptions.push(
        vscode.commands.registerCommand('autopilotML.history', () => {
            vscode.window.showInformationMessage('Chat History clicked (TODO: Implement history picker)');
        })
    );

    context.subscriptions.push(
        vscode.commands.registerCommand('autopilotML.toggleLayout', () => {
            vscode.window.showInformationMessage('Toggle Layout clicked (TODO: Implement layout switch)');
        })
    );

    context.subscriptions.push(
        vscode.commands.registerCommand('autopilotML.overflow', () => {
            vscode.window.showInformationMessage('More Actions clicked');
        })
    );
}

export function deactivate() {}
