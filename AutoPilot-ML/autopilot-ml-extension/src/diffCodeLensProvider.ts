import * as vscode from 'vscode';
import { DiffManager } from './diffManager';

export class DiffCodeLensProvider implements vscode.CodeLensProvider {

    private _onDidChangeCodeLenses: vscode.EventEmitter<void> = new vscode.EventEmitter<void>();
    public readonly onDidChangeCodeLenses: vscode.Event<void> = this._onDidChangeCodeLenses.event;

    constructor() {
        // Trigger updates when diffs are added/removed
        DiffManager.getInstance().onDidChange(() => {
            this.refresh();
        });
    }

    public refresh() {
        this._onDidChangeCodeLenses.fire();
    }

    public provideCodeLenses(document: vscode.TextDocument, token: vscode.CancellationToken): vscode.CodeLens[] | Thenable<vscode.CodeLens[]> {
        const diffs = DiffManager.getInstance().getPendingDiffs(document);
        const codeLenses: vscode.CodeLens[] = [];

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
