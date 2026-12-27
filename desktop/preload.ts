import { contextBridge, ipcRenderer } from 'electron';

contextBridge.exposeInMainWorld('desktopAPI', {
  isDesktop: true,
  getApiBaseUrl: (): Promise<string> => ipcRenderer.invoke('desktop:get-api-base-url'),
  getSystemSpecs: () => ipcRenderer.invoke('desktop:get-system-specs'),
});
