function bindAwake(contents, url, { powerSaveBlocker: blocker, powerMonitor: monitor }) {
  let id;
  function stop() {
    if (id !== undefined) blocker.stop(id);
    id = undefined;
  }
  function report(state) {
    if (!contents.isDestroyed() && contents.getURL() === url) {
      contents.send('awake:state', state);
    }
  }
  function battery() {
    stop();
    report('battery');
  }
  function request(event, enabled) {
    if (typeof enabled !== 'boolean' || event.sender !== contents ||
        !event.senderFrame || event.senderFrame !== contents.mainFrame ||
        event.senderFrame.url !== url) return;
    if (!enabled) {
      stop();
      return report('off');
    }
    try {
      if (monitor.isOnBatteryPower()) return battery();
      id ??= blocker.start('prevent-app-suspension');
      if (blocker.isStarted(id)) return report('active');
    } catch {
      // No activar si falla la consulta o el sistema rechaza la solicitud.
    }
    stop();
    report('error');
  }
  contents.ipc.on('awake:set', request);
  monitor.on('on-battery', battery);
  contents.on('did-start-loading', stop);
  contents.on('render-process-gone', stop);
  contents.once('destroyed', () => {
    monitor.off('on-battery', battery);
    stop();
  });
  return stop;
}

module.exports = { bindAwake };
