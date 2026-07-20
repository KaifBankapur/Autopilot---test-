"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.promptToImportExtensions = promptToImportExtensions;
const vscode = require("vscode");
const fs = require("fs");
const path = require("path");
const os = require("os");
async function promptToImportExtensions(context) {
    const STATE_KEY = 'autopilotML.hasPromptedForExtensions';
    // Check if we already prompted
    if (context.globalState.get(STATE_KEY)) {
        return;
    }
    const vscodeExtDir = path.join(os.homedir(), '.vscode', 'extensions');
    if (!fs.existsSync(vscodeExtDir)) {
        // No VS Code extensions found
        context.globalState.update(STATE_KEY, true);
        return;
    }
    const selection = await vscode.window.showInformationMessage('Would you like to import your extensions from VS Code? This will install them into AutoPilot-ML.', 'Import Extensions', 'Skip');
    context.globalState.update(STATE_KEY, true);
    if (selection === 'Import Extensions') {
        await importExtensions(vscodeExtDir);
    }
}
async function importExtensions(vscodeExtDir) {
    const folders = fs.readdirSync(vscodeExtDir);
    const extensionIds = new Set();
    for (const folder of folders) {
        if (folder.startsWith('.'))
            continue; // skip .obsolete, etc.
        const pkgPath = path.join(vscodeExtDir, folder, 'package.json');
        if (fs.existsSync(pkgPath)) {
            try {
                const pkgStr = fs.readFileSync(pkgPath, 'utf8');
                const pkg = JSON.parse(pkgStr);
                if (pkg.publisher && pkg.name) {
                    extensionIds.add(`${pkg.publisher}.${pkg.name}`);
                }
            }
            catch (err) {
                console.error('Failed to parse extension package.json:', pkgPath, err);
            }
        }
    }
    const idsToInstall = Array.from(extensionIds);
    if (idsToInstall.length === 0) {
        vscode.window.showInformationMessage('No VS Code extensions found to import.');
        return;
    }
    vscode.window.withProgress({
        location: vscode.ProgressLocation.Notification,
        title: "Importing VS Code Extensions...",
        cancellable: false
    }, async (progress) => {
        let successCount = 0;
        let failCount = 0;
        for (let i = 0; i < idsToInstall.length; i++) {
            const extId = idsToInstall[i];
            progress.report({
                message: `Installing ${extId} (${i + 1}/${idsToInstall.length})`,
                increment: (1 / idsToInstall.length) * 100
            });
            try {
                // Try to install from Open VSX
                await vscode.commands.executeCommand('workbench.extensions.installExtension', extId);
                successCount++;
            }
            catch (err) {
                console.error(`Failed to install ${extId}:`, err);
                failCount++;
            }
        }
        vscode.window.showInformationMessage(`Import complete! Successfully installed ${successCount} extensions.` + (failCount > 0 ? ` Failed to install ${failCount} extensions.` : ''));
    });
}
//# sourceMappingURL=importExtensions.js.map