"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.DiffManager = void 0;
const vscode = require("vscode");
class DiffManager {
    static instance;
    pendingDiffs = new Map();
    _onDidChange = new vscode.EventEmitter();
    onDidChange = this._onDidChange.event;
    // Cursor-style Green for additions (using native theme colors)
    additionDecoration = vscode.window.createTextEditorDecorationType({
        backgroundColor: new vscode.ThemeColor('diffEditor.insertedTextBackground'),
        isWholeLine: true,
        // Optional: add a tiny green border on the left to match Cursor
        borderStyle: 'solid',
        borderWidth: '0 0 0 3px',
        borderColor: new vscode.ThemeColor('diffEditor.insertedLineBackground') // fallback to similar color
    });
    // Cursor-style Red for deletions (using native theme colors)
    deletionDecoration = vscode.window.createTextEditorDecorationType({
        backgroundColor: new vscode.ThemeColor('diffEditor.removedTextBackground'),
        isWholeLine: true,
        textDecoration: 'line-through',
        opacity: '0.7',
        borderStyle: 'solid',
        borderWidth: '0 0 0 3px',
        borderColor: new vscode.ThemeColor('diffEditor.removedLineBackground')
    });
    static getInstance() {
        if (!DiffManager.instance) {
            DiffManager.instance = new DiffManager();
        }
        return DiffManager.instance;
    }
    async applyDiff(editor, originalStartLine, originalEndLine, newLines) {
        const diffId = Math.random().toString(36).substring(7);
        const doc = editor.document;
        let deletedRange = null;
        let addedRange;
        await editor.edit(editBuilder => {
            if (originalEndLine >= originalStartLine) {
                // There are lines being removed/replaced
                const startPos = new vscode.Position(originalStartLine, 0);
                const endPos = new vscode.Position(originalEndLine, doc.lineAt(originalEndLine).text.length);
                deletedRange = new vscode.Range(startPos, endPos);
                // We actually want to keep the old lines in the file temporarily so they can be shown in red!
                // So instead of deleting them, we just insert the new lines below them.
                const insertPos = new vscode.Position(originalEndLine + 1, 0);
                const newText = newLines.join('\n') + '\n';
                editBuilder.insert(insertPos, newText);
                const newStartLine = originalEndLine + 1;
                const newEndLine = newStartLine + newLines.length - 1;
                addedRange = new vscode.Range(new vscode.Position(newStartLine, 0), new vscode.Position(newEndLine, newLines[newLines.length - 1].length));
            }
            else {
                // Pure insertion
                const insertPos = new vscode.Position(originalStartLine, 0);
                const newText = newLines.join('\n') + '\n';
                editBuilder.insert(insertPos, newText);
                addedRange = new vscode.Range(new vscode.Position(originalStartLine, 0), new vscode.Position(originalStartLine + newLines.length - 1, newLines[newLines.length - 1].length));
            }
        });
        // Add to tracking
        this.pendingDiffs.set(diffId, {
            id: diffId,
            editor,
            addedRange: addedRange,
            deletedRange: deletedRange
        });
        this.updateDecorations(editor);
        this._onDidChange.fire();
        return diffId;
    }
    getPendingDiffs(document) {
        return Array.from(this.pendingDiffs.values()).filter(d => d.editor.document.uri.toString() === document.uri.toString());
    }
    async acceptDiff(diffId) {
        const diff = this.pendingDiffs.get(diffId);
        if (!diff)
            return;
        await diff.editor.edit(editBuilder => {
            // If accepted, we just need to delete the red lines
            if (diff.deletedRange) {
                // expand to cover the newline
                const fullDeleteRange = new vscode.Range(diff.deletedRange.start, new vscode.Position(diff.deletedRange.end.line + 1, 0));
                editBuilder.delete(fullDeleteRange);
            }
        });
        this.pendingDiffs.delete(diffId);
        this.updateDecorations(diff.editor);
        this._onDidChange.fire();
    }
    async rejectDiff(diffId) {
        const diff = this.pendingDiffs.get(diffId);
        if (!diff)
            return;
        await diff.editor.edit(editBuilder => {
            // If rejected, we delete the green lines
            const fullAddRange = new vscode.Range(diff.addedRange.start, new vscode.Position(diff.addedRange.end.line + 1, 0));
            editBuilder.delete(fullAddRange);
            // The red lines stay in the file, we just stop painting them red
        });
        this.pendingDiffs.delete(diffId);
        this.updateDecorations(diff.editor);
        this._onDidChange.fire();
    }
    updateDecorations(editor) {
        const diffs = Array.from(this.pendingDiffs.values()).filter(d => d.editor === editor);
        const additions = [];
        const deletions = [];
        diffs.forEach(diff => {
            additions.push({ range: diff.addedRange });
            if (diff.deletedRange) {
                deletions.push({ range: diff.deletedRange });
            }
        });
        editor.setDecorations(this.additionDecoration, additions);
        editor.setDecorations(this.deletionDecoration, deletions);
    }
}
exports.DiffManager = DiffManager;
//# sourceMappingURL=diffManager.js.map