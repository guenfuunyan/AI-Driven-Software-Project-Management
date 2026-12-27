import { app, BrowserWindow, ipcMain } from 'electron';
import os from 'os';
import path from 'path';
import { SidecarHandle, startAIServiceSidecar } from './pythonRunner';

let mainWindow: BrowserWindow | null = null;
let sidecar: SidecarHandle | null = null;

const isDev = process.env.ELECTRON_DEV === '1';

function resolveProjectRoot(): string {
  if (app.isPackaged) {
    return process.resourcesPath;
  }
  return path.resolve(__dirname, '..', '..');
}

function registerIpcHandlers() {
  ipcMain.handle('desktop:get-api-base-url', () => {
    return sidecar?.baseUrl || 'http://127.0.0.1:8000';
  });

  ipcMain.handle('desktop:get-system-specs', () => ({
    platform: process.platform,
    arch: process.arch,
    totalMemoryGb: Number((os.totalmem() / 1024 ** 3).toFixed(1)),
    freeMemoryGb: Number((os.freemem() / 1024 ** 3).toFixed(1)),
    cpuCount: os.cpus().length,
  }));
}

async function createMainWindow() {
  mainWindow = new BrowserWindow({
    width: 1400,
    height: 900,
    minWidth: 1080,
    minHeight: 700,
    backgroundColor: '#0f172a',
    title: 'AI-Driven Software Project Management (Local AI)',
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  if (isDev) {
    await mainWindow.loadURL('http://localhost:5173');
    mainWindow.webContents.openDevTools({ mode: 'detach' });
  } else {
    const indexPath = path.join(resolveProjectRoot(), 'frontend', 'dist', 'index.html');
    await mainWindow.loadFile(indexPath);
  }

  mainWindow.on('closed', () => {
    mainWindow = null;
  });
}

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  app.on('second-instance', () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore();
      mainWindow.focus();
    }
  });

  app.whenReady().then(async () => {
    registerIpcHandlers();
    const root = resolveProjectRoot();
    sidecar = await startAIServiceSidecar({
      aiServiceDir: path.join(root, 'ai-service'),
      userDataDir: app.getPath('userData'),
      preferredPort: 8000,
    });
    await createMainWindow();
  });

  app.on('before-quit', () => {
    sidecar?.stop();
  });

  app.on('window-all-closed', () => {
    sidecar?.stop();
    if (process.platform !== 'darwin') {
      app.quit();
    }
  });
}
