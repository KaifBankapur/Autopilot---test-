"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.DiffCodeLensProvider = void 0;
const vscode = require("vscode");
const diffManager_1 = require("./diffManager");
class DiffCodeLensProvider {
    _onDidChangeCodeLenses = new vscode.EventEmitter();
    onDidChangeCodeLenses = this._onDidChangeCodeLenses.event;
    constructor() {
        // Trigger updates when diffs are added/removed
        diffManager_1.DiffManager.getInstance().onDidChange(() => {
            this.refresh();
        });
    }
    refresh() {
        this._onDidChangeCodeLenses.fire();
    }
    provideCodeLenses(document, token) {
        const diffs = diffManager_1.DiffManager.getInstance().getPendingDiffs(document);
        const codeLenses = [];
        for (const diff of diffs) {
            // Place the CodeLens right above the added block (or deleted block if it exists)
            const line = diff.deletedRange ? diff.deletedRange.start.line : diff.addedRange.start.line;
            const range = new vscode.Range(line, 0, line, 0);
            // Accept CodeLens
            codeLenses.push(new vscode.CodeLens(range, {
                title: "$(check) Accept",
                command: "autopilotML.acceptDiff",
                arguments: [diff.id]
            }));
            // Reject CodeLens
            codeLenses.push(new vscode.CodeLens(range, {
                title: "$(close) Reject",
                command: "autopilotML.rejectDiff",
                arguments: [diff.id]
            }));
        }
        return codeLenses;
    }
}
exports.DiffCodeLensProvider = DiffCodeLensProvider;
//# sourceMappingURL=diffCodeLensProvider.js.map