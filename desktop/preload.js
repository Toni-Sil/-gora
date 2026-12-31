const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('electronAPI', {
  minimizeToTray: () => ipcRenderer.send('window-minimize-to-tray'),
  closeToTray: () => ipcRenderer.send('window-close-to-tray'),
  quitApp: () => ipcRenderer.send('app-quit'),
  updateSessionState: (state) => ipcRenderer.send('session-state', state),
  onTrayAction: (callback) => {
    const listener = (_event, action) => callback(action);
    ipcRenderer.on('tray-action', listener);
    return () => ipcRenderer.removeListener('tray-action', listener);
  },
  isDesktop: true
});
