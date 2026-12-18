const { app, BrowserWindow, protocol, session } = require('electron');
const { readFile } = require('node:fs/promises');
const path = require('node:path');

const origin = 'superdot://demo';
const assets = new Map([
  [origin + '/index.html', ['index.html', 'text/html']],
  [origin + '/style.css', ['style.css', 'text/css']],
  [origin + '/demo.js', ['demo.js', 'text/javascript']],
]);

app.enableSandbox();
app.commandLine.appendSwitch('disable-background-networking');
protocol.registerSchemesAsPrivileged([
  { scheme: 'superdot', privileges: { standard: true, secure: true } },
]);

app.whenReady().then(async () => {
  const local = session.fromPartition('persist:super-dot-desktop-demo');
  local.setPermissionRequestHandler((_contents, _permission, reply) => reply(false));
  local.setPermissionCheckHandler(() => false);
  local.on('will-download', event => event.preventDefault());
  local.webRequest.onBeforeRequest((request, reply) => {
    reply({ cancel: request.method !== 'GET' || !assets.has(request.url) });
  });
  local.protocol.handle('superdot', async request => {
    const asset = assets.get(request.url);
    if (!asset || request.method !== 'GET') return new Response(null, { status: 404 });
    const [file, type] = asset;
    return new Response(await readFile(path.join(__dirname, 'ui', file)), {
      headers: {
        'Content-Type': type + '; charset=utf-8',
        'Content-Security-Policy': "default-src 'none'; script-src 'self'; style-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
      },
    });
  });

  const window = new BrowserWindow({
    width: 1280, height: 820, minWidth: 440, minHeight: 530,
    backgroundColor: '#f5f5ef',
    autoHideMenuBar: true,
    webPreferences: {
      session: local,
      preload: path.join(__dirname, "preload.cjs"),
      sandbox: true,
      contextIsolation: true,
      nodeIntegration: false,
      webviewTag: false,
      devTools: false,
      spellcheck: false,
    },
  });
  window.removeMenu();
  const contents = window.webContents;
  contents.setWindowOpenHandler(() => ({ action: 'deny' }));
  for (const event of ['will-navigate', 'will-frame-navigate', 'will-redirect', 'will-attach-webview']) {
    contents.on(event, navigation => navigation.preventDefault());
  }
  const stop = require("./awake.cjs").bindAwake(contents, origin + "/index.html", require("electron"));
  app.once("will-quit", stop);
  await window.loadURL(origin + '/index.html');
}).catch(error => {
  console.error(error);
  app.exit(1);
});

app.on('window-all-closed', () => app.quit());
