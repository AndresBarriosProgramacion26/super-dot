const assert = require('node:assert/strict');
const http = require('node:http');
const { _electron } = require('playwright-core');

async function smoke() {
  let requests = 0;
  const probe = http.createServer((_request, response) => {
    requests++;
    response.end('Probe');
  });
  await new Promise(resolve => probe.listen(0, '127.0.0.1', resolve));
  const outside = 'http://127.0.0.1:' + probe.address().port;
  let desktop;
  try {
    const args = process.env.SUPERDOT_HEADLESS === '1' ? ['--ozone-platform=headless', '.'] : ['.'];
    desktop = await _electron.launch({ executablePath: require('electron'), args });
    const page = await desktop.firstWindow();
    await page.getByRole('heading', { name: 'Plan de ejemplo' }).waitFor();
    await page.getByRole('button', { name: 'Nueva conversación' }).press('Enter');
    await page.getByLabel('Mensaje', { exact: true }).fill('<b>Dato ficticio</b>');
    await page.getByRole('button', { name: 'Enviar' }).press('Enter');
    await page.getByText('<b>Dato ficticio</b>', { exact: true }).waitFor();
    assert.equal(await page.locator('#messages b').count(), 0);
    await page.getByLabel('Nuevo pendiente').fill('Pendiente de ejemplo');
    await page.getByRole('button', { name: 'Añadir pendiente' }).press('Enter');
    const checkbox = page.getByRole('checkbox', { name: 'Pendiente de ejemplo' });
    await checkbox.press('Space');
    assert(await checkbox.isChecked());
    await page.getByLabel('Nuevo recordatorio').fill('Recordatorio de ejemplo');
    await page.getByLabel('Fecha y hora local').fill('2035-06-01T10:30');
    await page.getByRole('button', { name: 'Añadir recordatorio' }).press('Enter');
    await page.locator('#reminders').getByText('Recordatorio de ejemplo').waitFor();

    assert.deepEqual(await page.evaluate(() => [
      typeof process, typeof require, typeof window.electron,
    ]), ['undefined', 'undefined', 'undefined']);
    const boundary = await desktop.evaluate(async ({ app, BrowserWindow }, url) => {
      const contents = BrowserWindow.getAllWindows()[0].webContents;
      const { sandbox, contextIsolation, nodeIntegration } = contents.getLastWebPreferences();
      let denied = false;
      try { await contents.session.fetch(url); } catch { denied = true; }
      return { sandbox, contextIsolation, nodeIntegration, denied, noSandbox: app.commandLine.hasSwitch('no-sandbox') };
    }, outside);
    assert.deepEqual(boundary, {
      sandbox: true, contextIsolation: true, nodeIntegration: false, denied: true, noSandbox: false,
    });
    assert.equal(await page.evaluate(url => window.open(url) === null, outside), true);
    const navigation = await desktop.evaluate(({ BrowserWindow }, url) => {
      const contents = BrowserWindow.getAllWindows()[0].webContents;
      return new Promise((resolve, reject) => {
        const timeout = setTimeout(() => reject(new Error('No se observó el intento de navegación.')), 5000);
        contents.once('will-frame-navigate', (event) => {
          clearTimeout(timeout);
          resolve({ blocked: event.defaultPrevented, current: contents.getURL() });
        });
        contents.executeJavaScript('location.href = ' + JSON.stringify(url)).catch(reject);
      });
    }, outside);
    assert.deepEqual(navigation, { blocked: true, current: 'superdot://demo/index.html' });
    assert.equal(desktop.windows().length, 1);
    assert.equal(requests, 0);
    console.log('Electron: chat, agenda, teclado, sandbox y navegación bloqueada; 0 peticiones al servidor de prueba.');
  } finally {
    try {
      if (desktop) await desktop.close();
    } finally {
      probe.close();
    }
  }
}

smoke().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
