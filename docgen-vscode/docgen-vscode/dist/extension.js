/******/ (() => { // webpackBootstrap
/******/ 	"use strict";
/******/ 	var __webpack_modules__ = ([
/* 0 */
/***/ (function(__unused_webpack_module, exports, __webpack_require__) {


var __createBinding = (this && this.__createBinding) || (Object.create ? (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    var desc = Object.getOwnPropertyDescriptor(m, k);
    if (!desc || ("get" in desc ? !m.__esModule : desc.writable || desc.configurable)) {
      desc = { enumerable: true, get: function() { return m[k]; } };
    }
    Object.defineProperty(o, k2, desc);
}) : (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    o[k2] = m[k];
}));
var __setModuleDefault = (this && this.__setModuleDefault) || (Object.create ? (function(o, v) {
    Object.defineProperty(o, "default", { enumerable: true, value: v });
}) : function(o, v) {
    o["default"] = v;
});
var __importStar = (this && this.__importStar) || (function () {
    var ownKeys = function(o) {
        ownKeys = Object.getOwnPropertyNames || function (o) {
            var ar = [];
            for (var k in o) if (Object.prototype.hasOwnProperty.call(o, k)) ar[ar.length] = k;
            return ar;
        };
        return ownKeys(o);
    };
    return function (mod) {
        if (mod && mod.__esModule) return mod;
        var result = {};
        if (mod != null) for (var k = ownKeys(mod), i = 0; i < k.length; i++) if (k[i] !== "default") __createBinding(result, mod, k[i]);
        __setModuleDefault(result, mod);
        return result;
    };
})();
Object.defineProperty(exports, "__esModule", ({ value: true }));
exports.activate = activate;
exports.deactivate = deactivate;
const vscode = __importStar(__webpack_require__(1));
const child_process_1 = __webpack_require__(2);
const path = __importStar(__webpack_require__(3));
function activate(context) {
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
        const format = config.get('outputFormat', 'md');
        const language = config.get('language', 'en');
        const loglevel = config.get('loggingLevel', 'info');
        const pythonConfigured = config.get('pythonPath', 'python');
        const projectPath = ws.uri.fsPath;
        const outputFile = format === 'md' ? 'documentation.md' : 'documentation.txt';
        // Hitta vägen till Python-skriptet
        const scriptPath = path.join(context.extensionPath, 'scripts', 'documentation.py');
        const extensionFolder = path.basename(context.extensionPath);
        // Funktion för att hitta fungerande Python
        function getPythonPath(configuredPath) {
            const tryPaths = [configuredPath, 'python3', 'python'];
            for (const p of tryPaths) {
                try {
                    (0, child_process_1.execSync)(`${p} --version`, { stdio: 'ignore' });
                    return p;
                }
                catch {
                    continue;
                }
            }
            throw new Error('Python kunde inte hittas. Kontrollera inställningarna eller PATH.');
        }
        let pythonPath;
        try {
            pythonPath = getPythonPath(pythonConfigured);
        }
        catch (err) {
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
            return new Promise((resolve, reject) => {
                const py = (0, child_process_1.spawn)(pythonPath, args, { cwd: projectPath });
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
                    }
                    else {
                        vscode.window.showErrorMessage('Fel vid generering: ' + (stderr || `exit ${code}`));
                        reject(new Error(stderr || `exit ${code}`));
                    }
                });
            });
        });
    });
    context.subscriptions.push(disposable);
}
function deactivate() { }


/***/ }),
/* 1 */
/***/ ((module) => {

module.exports = require("vscode");

/***/ }),
/* 2 */
/***/ ((module) => {

module.exports = require("child_process");

/***/ }),
/* 3 */
/***/ ((module) => {

module.exports = require("path");

/***/ })
/******/ 	]);
/************************************************************************/
/******/ 	// The module cache
/******/ 	var __webpack_module_cache__ = {};
/******/ 	
/******/ 	// The require function
/******/ 	function __webpack_require__(moduleId) {
/******/ 		// Check if module is in cache
/******/ 		var cachedModule = __webpack_module_cache__[moduleId];
/******/ 		if (cachedModule !== undefined) {
/******/ 			return cachedModule.exports;
/******/ 		}
/******/ 		// Create a new module (and put it into the cache)
/******/ 		var module = __webpack_module_cache__[moduleId] = {
/******/ 			// no module.id needed
/******/ 			// no module.loaded needed
/******/ 			exports: {}
/******/ 		};
/******/ 	
/******/ 		// Execute the module function
/******/ 		__webpack_modules__[moduleId].call(module.exports, module, module.exports, __webpack_require__);
/******/ 	
/******/ 		// Return the exports of the module
/******/ 		return module.exports;
/******/ 	}
/******/ 	
/************************************************************************/
/******/ 	
/******/ 	// startup
/******/ 	// Load entry module and return exports
/******/ 	// This entry module is referenced by other modules so it can't be inlined
/******/ 	var __webpack_exports__ = __webpack_require__(0);
/******/ 	module.exports = __webpack_exports__;
/******/ 	
/******/ })()
;
//# sourceMappingURL=extension.js.map