// Runs extension.js in node with a stand-in for the editor and for child_process (DEV-364).
// Input: argv[2] is JSON {replies: [{match, code, stdout, stderr}], file, line, lineText, dirty, confirm, command}.
const Module = require('module');
const path = require('path');
const input = JSON.parse(process.argv[2]);
const root = path.resolve('/ws');
const calls = [];
const decorations = {};
let enabled = true;
let signalPending;
const pending = new Promise(resolve => { signalPending = resolve; });
const shown = [];
const commands = {};
const disposable = { dispose() {} };
class Item { constructor(label) { this.label = label; } }
class Kinded { constructor(title, kind) { this.title = title; this.kind = kind; } }
const document = {
    uri: { fsPath: path.join(root, input.file) }, isDirty: Boolean(input.dirty), lineAt: () => ({ text: input.lineText })
};
const say = kind => async (text, ...rest) => {
    shown.push({ kind, text });
    return kind === 'warning' && input.confirm ? rest[rest.length - 1] : undefined;
};
const anything = new Proxy(function () {}, { get: (_, key) => (key === 'then' ? undefined : anything), apply: () => disposable, construct: () => ({}) });
const vscode = {
    workspace: {
        workspaceFolders: [{ uri: { fsPath: root } }], textDocuments: [document],
        getConfiguration: () => ({ get: (key, fallback) => key === 'enableGutterHotspots' ? enabled : fallback }),
        onDidSaveTextDocument: () => disposable
    },
    window: new Proxy({
        activeTextEditor: { document, selection: { active: { line: input.line } },
            setDecorations(icon, ranges) { decorations[icon] = ranges.map(range => range.start.line); } },
        createTextEditorDecorationType: options => path.basename(options.gutterIconPath, '.svg'),
        showInformationMessage: say('info'), showWarningMessage: say('warning'), showErrorMessage: say('error'),
        createStatusBarItem: () => ({ show() {} })
    }, { get: (known, key) => (key in known ? known[key] : anything) }),
    commands: { registerCommand: (name, run) => { commands[name] = run; return disposable; } },
    EventEmitter: class { constructor() { this.event = () => disposable; } fire() {} },
    TreeItem: Item, CodeAction: Kinded, CodeLens: Item, Range: class { constructor(line) { this.start = { line }; } }, ThemeColor: class {},
    CodeActionKind: { QuickFix: 'quickfix', Refactor: 'refactor' }, TreeItemCollapsibleState: {},
    StatusBarAlignment: {}, OverviewRulerLane: {}, ConfigurationTarget: {}, languages: anything, env: anything, Uri: anything
};
const children = {
    execFile(command, args, options, done) {
        calls.push({ command, args, shell: Boolean(options.shell) });
        const line = args.join(' ');
        const reply = input.replies.find(r => (!r.command || r.command === command) && line.includes(r.match)) || { stdout: '{}' };
        const error = reply.code ? Object.assign(new Error(`Command failed: ${line}`), { code: reply.code }) : null;
        const finish = () => done(error, reply.stdout || '', reply.stderr || '');
        if (reply.defer) {
            input.replies.splice(input.replies.indexOf(reply), 1);
            signalPending(finish);
        } else {
            setImmediate(finish);
        }
    },
    exec() { throw new Error('a shell was used'); }
};
const load = Module._load;
Module._load = (name, ...rest) => (name === 'vscode' ? vscode : name === 'child_process' ? children : load(name, ...rest));

(async () => {
    const extension = require(path.join(__dirname, '..', 'extension', 'extension.js'));
    if (input.gutter) {
        const gutter = new extension.AgtoosaGutterDecorator(root);
        const first = gutter.updateDecorations(vscode.window.activeTextEditor);
        if (input.overlap) {
            const release = await pending;
            enabled = input.overlap !== 'disable';
            await gutter.updateDecorations(vscode.window.activeTextEditor);
            release();
        }
        await first;
        process.stdout.write(JSON.stringify({ calls, decorations, shown }));
        return;
    }
    const provider = new extension.AgtoosaCodeActionProvider(root);
    await provider.refreshFindings();
    const actions = provider.provideCodeActions(document, { start: { line: input.line } }) || [];
    const drift = new extension.AgtoosaDriftProvider(root);
    await drift.review();
    const tree = (await drift.getChildren()).map(item => item.label);
    extension.activate({ subscriptions: [] });
    await new Promise(resolve => setTimeout(resolve, 50));
    calls.length = 0;
    if (input.command) await commands[input.command](input.pass ? actions.find(a => a.command.command === input.command).command.arguments[0] : undefined);
    process.stdout.write(JSON.stringify({ actions: actions.map(a => a.command.command), tree, calls, shown }));
})().catch(error => { console.error(error); process.exit(1); });
