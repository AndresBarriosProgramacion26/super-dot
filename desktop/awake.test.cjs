const test = require('node:test');
const assert = require('node:assert/strict');
const { EventEmitter } = require('node:events');
const { bindAwake } = require('./awake.cjs');

function setup() {
  const url = 'superdot://demo/index.html';
  const calls = [];
  const states = [];
  const contents = Object.assign(new EventEmitter(), {
    ipc: new EventEmitter(), mainFrame: { url }, getURL: () => url,
    isDestroyed: () => false, send: (_, state) => states.push(state),
  });
  const monitor = new EventEmitter();
  monitor.isOnBatteryPower = () => false;
  const blocker = {
    start(mode) { calls.push(mode); return 0; },
    isStarted: id => id === 0,
    stop: id => calls.push(id),
  };
  const quit = bindAwake(contents, url, { powerSaveBlocker: blocker, powerMonitor: monitor });
  const set = (value, frame = contents.mainFrame) =>
    contents.ipc.emit('awake:set', { sender: contents, senderFrame: frame }, value);
  return { contents, monitor, set, calls, states, quit };
}

test('booleano estricto y solo el marco principal local', () => {
  const { contents, set, calls } = setup();
  for (const bad of [1, 'true', {}, null]) set(bad);
  set(true, { ...contents.mainFrame });
  contents.mainFrame.url = 'about:blank';
  set(true);
  assert.deepEqual(calls, []);
});

test('apagado inicial, activación única, apagado y salida', () => {
  const { set, calls, quit } = setup();
  assert.deepEqual(calls, []);
  set(true);
  set(true);
  set(false);
  set(true);
  quit();
  quit();
  assert.deepEqual(calls, ['prevent-app-suspension', 0, 'prevent-app-suspension', 0]);
});

test('batería libera e impide activar, corriente no reactiva', () => {
  const { monitor, set, calls, states } = setup();
  set(true);
  monitor.emit('on-battery');
  monitor.isOnBatteryPower = () => true;
  set(true);
  monitor.emit('on-ac');
  assert.deepEqual(states, ['active', 'battery', 'battery']);
  assert.deepEqual(calls, ['prevent-app-suspension', 0]);
});

test('recarga, fallo y cierre liberan la solicitud', () => {
  const { contents, monitor, set, calls } = setup();
  for (const name of ['did-start-loading', 'render-process-gone', 'destroyed']) {
    set(true);
    contents.emit(name);
    assert.equal(calls.at(-1), 0);
  }
  assert.equal(monitor.listenerCount('on-battery'), 0);
});
