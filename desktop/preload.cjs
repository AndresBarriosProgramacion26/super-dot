const { ipcRenderer } = require('electron');

window.addEventListener('DOMContentLoaded', () => {
  const button = document.getElementById('awake');
  const status = document.getElementById('awake-state');
  const labels = {
    active: 'Solicitud al sistema activa. La pantalla puede apagarse y el equipo aún puede suspenderse.',
    off: 'Desactivado',
    battery: 'Desactivado por batería. Al conectar la corriente, vuelve a activarlo manualmente.',
    error: 'No se pudo activar la solicitud.',
  };
  ipcRenderer.on('awake:state', (_event, state) => {
    button.setAttribute('aria-pressed', String(state === 'active'));
    status.textContent = labels[state];
  });
  button.addEventListener('click', event => {
    if (event.isTrusted) ipcRenderer.send('awake:set', button.getAttribute('aria-pressed') !== 'true');
  });
  button.disabled = false;
});
