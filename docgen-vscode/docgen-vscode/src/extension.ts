import * as vscode from 'vscode';
import { spawn, execSync } from 'child_process';
import * as path from 'path';

export function activate(context: vscode.ExtensionContext) {

	const disposable = vscode.commands.registerCommand('docgen.generate', async () => {
		const ws = vscode.workspace.workspaceFolders?.[0];
		if (!ws) {
			vscode.window.showErrorMessage('Öppna en mapp (workspace) först.');
			return;
		}

		// Skapa OutputChannel för loggning
		const outputChannel = vscode.window.createOutputChannel("DocGen");
		outputChannel.show(true);

		// Läs användarinställningar
		const config = vscode.workspace.getConfiguration('docgen');
		const format = config.get<string>('outputFormat', 'md');
		const language = config.get<string>('language', 'en');
		const loglevel = config.get<string>('loggingLevel', 'info');
		const pythonConfigured = config.get<string>('pythonPath', 'python');

		const projectPath = ws.uri.fsPath;
		const outputFile = format === 'md' ? 'documentation.md' : 'documentation.txt';

		// Hitta vägen till Python-skriptet
		const scriptPath = path.join(context.extensionPath, 'scripts', 'documentation.py');
		const extensionFolder = path.basename(context.extensionPath);

		// Funktion för att hitta fungerande Python
		function getPythonPath(configuredPath: string): string {
			const tryPaths = [configuredPath, 'python3', 'python'];
			for (const p of tryPaths) {
				try {
					execSync(`${p} --version`, { stdio: 'ignore' });
					return p;
				} catch {
					continue;
				}
			}
			throw new Error('Python kunde inte hittas. Kontrollera inställningarna eller PATH.');
		}

		let pythonPath: string;
		try {
			pythonPath = getPythonPath(pythonConfigured);
		} catch (err: any) {
			vscode.window.showErrorMessage(err.message);
			return;
		}

		const args = [
			scriptPath,
			'--path', projectPath,
			'--exclude', extensionFolder,
			'--format', format,
			'--language', language,
			'--loglevel', loglevel,
			'--output', path.join(projectPath, outputFile)
		];

		// Kör Python med progress
		await vscode.window.withProgress({
			location: vscode.ProgressLocation.Notification,
			title: 'Genererar dokumentation...',
			cancellable: false
		}, () => {
			return new Promise<void>((resolve, reject) => {
				const py = spawn(pythonPath, args, { cwd: projectPath });

				let stderr = '';
				py.stdout.on('data', (data) => {
					outputChannel.append(data.toString());
				});
				py.stderr.on('data', (data) => {
					stderr += data.toString();
					outputChannel.append(data.toString());
				});

				py.on('close', (code) => {
					if (code === 0) {
						vscode.window.showInformationMessage(`✅ Dokumentation genererad: ${outputFile}`);
						const docUri = vscode.Uri.file(path.join(projectPath, outputFile));
						vscode.workspace.openTextDocument(docUri).then(doc => vscode.window.showTextDocument(doc));
						resolve();
					} else {
						vscode.window.showErrorMessage('Fel vid generering: ' + (stderr || `exit ${code}`));
						reject(new Error(stderr || `exit ${code}`));
					}
				});
			});
		});
	});

	context.subscriptions.push(disposable);
}

export function deactivate() {}
