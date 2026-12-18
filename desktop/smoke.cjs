const assert = require('node:assert/strict');
const http = require('node:http');
const { mkdtemp, rm } = require('node:fs/promises');
const { tmpdir } = require('node:os');
const { join } = require('node:path');
const { _electron } = require('playwright-core');

async function smoke() {
  let requests = 0;
  const probe = http.createServer((_request, response) => {
    requests++;
    response.end('Probe');
  });
  await new Promise(resolve => probe.listen(0, '127.0.0.1', resolve));
  const outside = 'http://127.0.0.1:' + probe.address().port;
  const profile = await mkdtemp(join(tmpdir(), 'superdot-test-'));
  const otherProfile = await mkdtemp(join(tmpdir(), 'superdot-isolated-'));
  let desktop;
  try {
    const args = process.env.SUPERDOT_HEADLESS === '1' ? ['--ozone-platform=headless', '.'] : ['.'];
    const launch = userData => _electron.launch({ executablePath: require('electron'),
      args: ['--user-data-dir=' + userData, ...args] });
    desktop = await launch(profile);
    const page = await desktop.firstWindow();
    const awake = page.locator("#awake");
    await awake.waitFor();
    assert.equal(await awake.getAttribute("aria-pressed"), "false");
    await awake.press("Space");
    await page.waitForFunction(() => document.querySelector("#awake-state").textContent !== "Desactivado", null, { timeout: 4000 });
    console.log(await page.locator("#awake-state").innerText());
    if (await desktop.evaluate(({ powerMonitor }) => !powerMonitor.isOnBatteryPower())) {
      assert.equal(await awake.getAttribute("aria-pressed"), "true");
      await awake.press("Space");
      await page.locator("#awake[aria-pressed=false]").waitFor();
    }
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
    await desktop.close();
    desktop = await launch(profile);
    const reopened = await desktop.firstWindow();
    await reopened.getByRole('button', { name: 'Conversación 2' }).press('Enter');
    await reopened.getByText('<b>Dato ficticio</b>', { exact: true }).waitFor();
    assert(await reopened.getByRole('checkbox', { name: 'Pendiente de ejemplo' }).isChecked());
    await reopened.locator('#reminders').getByText('Recordatorio de ejemplo').waitFor();
    await reopened.evaluate(() => {
      Storage.prototype.setItem = () => { throw new Error('Fallo de prueba'); };
    });
    await reopened.getByLabel('Nuevo pendiente').fill('No guardado');
    await reopened.getByRole('button', { name: 'Añadir pendiente' }).press('Enter');
    await reopened.getByText('No se guardaron los últimos cambios.', { exact: false }).waitFor();
    const key = 'superdot.desktop.demo.v1';
    const saved = await reopened.evaluate(name => localStorage.getItem(name), key);
    assert(saved.includes('Pendiente de ejemplo') && !saved.includes('No guardado'));
    await reopened.reload();
    await reopened.evaluate(name => localStorage.setItem(name, '{dañado'), key);
    await desktop.close();
    desktop = await launch(profile);
    const corrupt = await desktop.firstWindow();
    await corrupt.getByText('No se pudo leer la copia local.', { exact: false }).waitFor();
    await corrupt.getByRole('button', { name: 'Nueva conversación' }).press('Enter');
    assert.equal(await corrupt.evaluate(name => localStorage.getItem(name), key), '{dañado');
    await desktop.close();
    desktop = await launch(otherProfile);
    const isolated = await desktop.firstWindow();
    await isolated.getByRole('heading', { name: 'Plan de ejemplo' }).waitFor();
    assert.equal(await isolated.getByRole('checkbox', { name: 'Pendiente de ejemplo' }).count(), 0);
    assert.equal(await isolated.evaluate(name => localStorage.getItem(name), key), null);
    assert.equal(requests, 0);
    console.log('Electron: reapertura, perfiles aislados, escritura fallida, corrupción y sandbox; 0 peticiones a prueba.');
  } finally {
    try {
      if (desktop) await desktop.close();
    } finally {
      probe.close();
      await Promise.all([profile, otherProfile].map(directory => rm(directory, { recursive: true, force: true })));
    }
  }
}

smoke().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
