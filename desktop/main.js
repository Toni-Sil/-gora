const { app, BrowserWindow, Tray, Menu, nativeImage, ipcMain, session } = require('electron');
const path = require('path');
const zlib = require('zlib');

let mainWindow = null;
let tray = null;
let trayState = { state: 'Iniciando', capturing: false };
app.isQuitting = false;

// Garante instância única: abrir novamente restaura a janela que estava na bandeja
const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
}

function showMainWindow() {
  if (!mainWindow) {
    createWindow();
    return;
  }
  if (mainWindow.isMinimized()) mainWindow.restore();
  mainWindow.show();
  mainWindow.focus();
}

// Gera ícone PNG 32x32 válido e nítido (anel dourado sobre núcleo escuro da Ágora)
function crc32(buf) {
  let c = 0xffffffff;
  for (let i = 0; i < buf.length; i += 1) {
    c ^= buf[i];
    for (let j = 0; j < 8; j += 1) {
      c = (c >>> 1) ^ (0xedb88320 & -(c & 1));
    }
  }
  return (c ^ 0xffffffff) >>> 0;
}

function pngChunk(type, data) {
  const typeBuf = Buffer.from(type, 'ascii');
  const lenBuf = Buffer.alloc(4);
  lenBuf.writeUInt32BE(data.length, 0);
  const crcBuf = Buffer.alloc(4);
  crcBuf.writeUInt32BE(crc32(Buffer.concat([typeBuf, data])), 0);
  return Buffer.concat([lenBuf, typeBuf, data, crcBuf]);
}

function createTrayIcon() {
  const size = 32;
  const raw = Buffer.alloc((size * 4 + 1) * size);
  const cx = (size - 1) / 2;
  const cy = (size - 1) / 2;

  for (let y = 0; y < size; y += 1) {
    const rowStart = y * (size * 4 + 1);
    raw[rowStart] = 0; // filter byte
    for (let x = 0; x < size; x += 1) {
      const idx = rowStart + 1 + x * 4;
      const dist = Math.hypot(x - cx, y - cy);

      if (dist <= 15.2) {
        if (dist >= 9.0 && dist <= 12.2) {
          // Anel dourado luminoso
          raw[idx] = 244;
          raw[idx + 1] = 194;
          raw[idx + 2] = 108;
          raw[idx + 3] = 255;
        } else if (dist > 12.2 && dist <= 14.5) {
          // Halo âmbar suave
          raw[idx] = 180;
          raw[idx + 1] = 128;
          raw[idx + 2] = 62;
          raw[idx + 3] = 180;
        } else {
          // Fundo/núcleo negro cósmico
          raw[idx] = 8;
          raw[idx + 1] = 8;
          raw[idx + 2] = 14;
          raw[idx + 3] = 255;
        }
      } else {
        // Transparente fora do círculo
        raw[idx] = 0;
        raw[idx + 1] = 0;
        raw[idx + 2] = 0;
        raw[idx + 3] = 0;
      }
    }
  }

  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(size, 0);
  ihdr.writeUInt32BE(size, 4);
  ihdr[8] = 8; // bit depth
  ihdr[9] = 6; // RGBA
  ihdr[10] = 0;
  ihdr[11] = 0;
  ihdr[12] = 0;

  const png = Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    pngChunk('IHDR', ihdr),
    pngChunk('IDAT', zlib.deflateSync(raw)),
    pngChunk('IEND', Buffer.alloc(0)),
  ]);
  return nativeImage.createFromBuffer(png);
}

function loadLocalApp(win) {
  const localDistFile = path.join(__dirname, '../frontend/dist/index.html');
  const localServerUrl = 'http://127.0.0.1:8000/';

  win.loadURL(localServerUrl, { extraHeaders: 'pragma: no-cache\n' }).catch(() => {
    win.loadFile(localDistFile).catch((err) => {
      console.error('Falha ao carregar página local da Ágora:', err);
    });
  });
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1180,
    height: 800,
    minWidth: 840,
    minHeight: 620,
    backgroundColor: '#030306',
    title: 'Ágora — Espaço para Pensar',
    icon: createTrayIcon(),
    autoHideMenuBar: true,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      nodeIntegration: false,
      contextIsolation: true,
      backgroundThrottling: false
    }
  });

  loadLocalApp(mainWindow);

  // Logs de diagnóstico para capturar qualquer erro da tela local no Electron
  mainWindow.webContents.on('did-fail-load', (_event, errorCode, errorDescription, validatedURL) => {
    console.error(`[ELECTRON did-fail-load] ${errorCode} ${errorDescription} -> ${validatedURL}`);
  });
  mainWindow.webContents.on('render-process-gone', (_event, details) => {
    console.error('[ELECTRON render-process-gone]', details);
  });
  mainWindow.webContents.on('console-message', (_event, level, message, line, sourceId) => {
    if (level >= 2) {
      console.error(`[UI console lv=${level}] ${message} (${sourceId}:${line})`);
    }
  });

  // Fechar (X) esconde na bandeja (SDD OPS01); minimizar (_) permanece visível na barra de tarefas
  mainWindow.on('close', (event) => {
    if (!app.isQuitting) {
      event.preventDefault();
      mainWindow.hide();
      return false;
    }
  });
}

function refreshTray() {
  if (!tray) return;
  const paused = trayState.state === 'Pausada';
  const captureLabel = trayState.capturing ? 'capturando' : paused ? 'pausada' : 'microfone inativo';
  tray.setToolTip(`Ágora — ${trayState.state} (${captureLabel})`);
  const contextMenu = Menu.buildFromTemplate([
    {
      label: 'Abrir Ágora',
      click: showMainWindow
    },
    {
      label: `Status: ${trayState.state} · ${captureLabel}`,
      enabled: false
    },
    { type: 'separator' },
    {
      label: paused ? 'Retomar conversa' : 'Pausar conversa',
      click: () => mainWindow?.webContents.send('tray-action', paused ? 'resume' : 'pause')
    },
    {
      label: 'Recarregar interface',
      click: () => mainWindow && loadLocalApp(mainWindow)
    },
    { type: 'separator' },
    {
      label: 'Sair do Ágora',
      click: () => {
        app.isQuitting = true;
        app.quit();
      }
    }
  ]);

  tray.setContextMenu(contextMenu);
}

function setupTray() {
  const icon = createTrayIcon();
  tray = new Tray(icon);
  refreshTray();

  tray.on('click', showMainWindow);
  tray.on('double-click', showMainWindow);
}

ipcMain.on('window-minimize-to-tray', () => {
  if (mainWindow) mainWindow.minimize();
});

ipcMain.on('window-close-to-tray', () => {
  if (mainWindow) mainWindow.hide();
});

ipcMain.on('app-quit', () => {
  app.isQuitting = true;
  app.quit();
});

ipcMain.on('session-state', (_event, nextState) => {
  trayState = {
    state: typeof nextState?.state === 'string' ? nextState.state : trayState.state,
    capturing: Boolean(nextState?.capturing)
  };
  refreshTray();
});

app.on('second-instance', () => {
  showMainWindow();
});

app.whenReady().then(async () => {
  if (!gotLock) return;

  // Garante permissão explícita de microfone/mídia e evita cache de bundle antigo no Electron
  const defaultSession = session.defaultSession;
  await defaultSession.clearCache();
  defaultSession.setPermissionRequestHandler((_webContents, permission, callback) => {
    if (permission === 'media' || permission === 'audioCapture' || permission === 'microphone') {
      callback(true);
      return;
    }
    callback(false);
  });
  defaultSession.setPermissionCheckHandler((_webContents, permission) => {
    return permission === 'media' || permission === 'audioCapture' || permission === 'microphone';
  });

  createWindow();
  setupTray();

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
    else showMainWindow();
  });
});

app.on('before-quit', () => {
  app.isQuitting = true;
});

app.on('window-all-closed', () => {
  // No Windows, mantemos o app rodando na bandeja mesmo com janelas fechadas (conforme SDD RF04)
});
