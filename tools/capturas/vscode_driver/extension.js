// Extensión auxiliar para las capturas de VS Code del curso.
//
// run_caps.sh la instala en una instancia de VS Code AISLADA (con su propio
// --user-data-dir y --extensions-dir) y elige el escenario con variables de entorno:
//   CAPTURA_VSCODE=<escenario>   extensiones | debug_python | debug_cpp | install_tree
//   CAPTURA_LISTO=<archivo>      se escribe «ok» cuando la ventana está lista
// Sin esas variables no hace nada. Usa solo la API pública de VS Code
// (https://code.visualstudio.com/api/references/vscode-api) y comandos del
// propio editor: es lo mismo que haría una persona con el ratón.

const vscode = require('vscode');
const fs = require('fs');
const path = require('path');

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const run = (cmd, ...args) => vscode.commands.executeCommand(cmd, ...args);

// Abre un archivo y pone un breakpoint en la primera línea que contiene «texto».
async function openWithBreakpoint(file, texto) {
  const doc = await vscode.workspace.openTextDocument(file);
  const line = doc.getText().split('\n').findIndex((l) => l.includes(texto));
  if (line < 0) {
    throw new Error(`No se encuentra «${texto}» en ${file.fsPath}`);
  }
  await vscode.window.showTextDocument(doc, { preview: false });
  vscode.debug.addBreakpoints([
    new vscode.SourceBreakpoint(new vscode.Location(file, new vscode.Position(line, 0))),
  ]);
  return line;
}

// Espera a que el depurador se pare en la línea «linea» (0-based) de «archivo».
// No basta con que haya un frame activo: gdb también se detiene un instante por
// señales (p. ej. las de LTTng) y sigue solo.
async function waitForStop(segundos, archivo, linea) {
  for (let i = 0; i < segundos * 4; i++) {
    const item = vscode.debug.activeStackItem;
    if (item && item.frameId !== undefined) {
      try {
        const st = await item.session.customRequest('stackTrace',
          { threadId: item.threadId, startFrame: 0, levels: 1 });
        const f = st.stackFrames[0];
        if (f && f.source && f.source.path && f.source.path.endsWith(archivo) &&
            f.line === linea + 1) {
          return;
        }
      } catch (e) {
        // El hilo ha vuelto a correr entre la comprobación y la petición.
      }
    }
    await sleep(250);
  }
  throw new Error('El depurador no se ha parado en el breakpoint');
}

const ESCENARIOS = {
  // Vista Extensiones con el filtro @recommended (lee .vscode/extensions.json).
  // Se abre .vscode/extensions.json, que es de donde salen, y se filtra por
  // @recommended:workspace (solo las del curso, sin las que sugiere el Marketplace).
  async extensiones(root) {
    await sleep(3000);
    await vscode.window.showTextDocument(
      vscode.Uri.joinPath(root, '.vscode/extensions.json'), { preview: false });
    await run('workbench.extensions.search', '@recommended:workspace');
    await sleep(15000);  // la lista se rellena con datos del Marketplace
  },

  // Python: breakpoint en «self.count_ += 1» y F5 con la configuración del curso.
  async debug_python(root) {
    const file = vscode.Uri.joinPath(root, 'ros2_ws/src/m0_0_hello_py/m0_0_hello_py/hello_node.py');
    const bp = await openWithBreakpoint(file, 'self.count_ += 1');
    await vscode.debug.startDebugging(vscode.workspace.workspaceFolders[0],
      'Python: nodo ROS 2 (archivo actual)');
    await waitForStop(60, 'hello_node.py', bp);
    await sleep(2000);
    // Panel Variables: Locals > self desplegado, para ver count_.
    await run('workbench.debug.action.focusVariablesView');
    await sleep(500);
    // Locals puede llegar ya desplegado o no: se pliega y se despliega para
    // partir siempre del mismo estado; su primer hijo es self.
    await run('list.focusFirst');
    await run('list.collapse');
    await sleep(300);
    await run('list.expand');
    await sleep(1000);
    await run('list.focusDown');
    await run('list.expand');
    await sleep(2500);
  },

  // C++: la configuración «C++: lanzar nodo con gdb» con sus valores por defecto
  // (m0_0_hello_cpp, hello_node). Sin preLaunchTask: run_caps.sh ya compiló el
  // paquete en Debug, que es lo que hace esa tarea.
  async debug_cpp(root) {
    const file = vscode.Uri.joinPath(root, 'ros2_ws/src/m0_0_hello_cpp/src/hello_node.cpp');
    const bp = await openWithBreakpoint(file, '++count_;');
    const ws = path.join(root.fsPath, 'ros2_ws');
    await vscode.debug.startDebugging(vscode.workspace.workspaceFolders[0], {
      name: 'C++: lanzar nodo con gdb',
      type: 'cppdbg',
      request: 'launch',
      program: path.join(ws, 'install/m0_0_hello_cpp/lib/m0_0_hello_cpp/hello_node'),
      args: [],
      cwd: ws,
      stopAtEntry: false,
      externalConsole: false,
      MIMode: 'gdb',
      miDebuggerPath: '/usr/bin/gdb',
      setupCommands: [{ text: '-enable-pretty-printing', ignoreFailures: true }],
    });
    await waitForStop(90, 'hello_node.cpp', bp);
    await sleep(2000);
    // count_ se añade al panel Watch («Add Selection to Watch» sobre el
    // código): no depende de cómo gdb ordene las variables de Locals.
    const ed = vscode.window.activeTextEditor;
    const line = ed.document.getText().split('\n').findIndex((l) => l.includes('++count_;'));
    const col = ed.document.lineAt(line).text.indexOf('count_');
    ed.selection = new vscode.Selection(line, col, line, col + 'count_'.length);
    await run('editor.debug.action.selectionToWatch');
    await sleep(3000);
  },

  // Explorador con install/m1_1_workspace_py desplegado (lib/ y share/).
  async install_tree(root) {
    await run('workbench.view.explorer');
    await run('workbench.files.action.collapseExplorerFolders');
    const base = 'ros2_ws/install/m1_1_workspace_py';
    for (const rel of [
      'lib/m1_1_workspace_py/workspace_info',
      'lib/python3.14/site-packages/m1-1-workspace-py.egg-link',
      'share/m1_1_workspace_py/package.xml',
      'share/ament_index/resource_index/packages/m1_1_workspace_py',
    ]) {
      await run('revealInExplorer', vscode.Uri.joinPath(root, base, rel));
      await sleep(400);
    }
    // El enlace de package.xml abierto, para ver a dónde apunta en la pestaña.
    await vscode.window.showTextDocument(
      vscode.Uri.joinPath(root, base, 'share/m1_1_workspace_py/package.xml'), { preview: false });
    await run('revealInExplorer',
      vscode.Uri.joinPath(root, base, 'share/m1_1_workspace_py/package.xml'));
    await sleep(2500);
  },
};

async function activate() {
  const escenario = process.env.CAPTURA_VSCODE;
  const listo = process.env.CAPTURA_LISTO;
  if (!escenario || !listo || !vscode.workspace.workspaceFolders) {
    return;
  }
  try {
    await ESCENARIOS[escenario](vscode.workspace.workspaceFolders[0].uri);
    // El aviso «¿instalar las extensiones recomendadas?» solo interesa en la
    // captura de extensiones; en las demás tapa parte de la ventana.
    if (escenario !== 'extensiones') {
      await run('notifications.clearAll');
      await sleep(500);
    }
    fs.writeFileSync(listo, 'ok');
  } catch (err) {
    fs.writeFileSync(listo, `ERROR ${err.stack || err}`);
  }
}

module.exports = { activate, deactivate() {} };
