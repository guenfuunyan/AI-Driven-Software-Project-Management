/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_URL?: string;
  readonly VITE_API_BASE_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}

interface DesktopAPI {
  isDesktop: boolean;
  getApiBaseUrl: () => Promise<string>;
  getSystemSpecs: () => Promise<{
    platform: string;
    arch: string;
    totalMemoryGb: number;
    freeMemoryGb: number;
    cpuCount: number;
  }>;
}

interface Window {
  desktopAPI?: DesktopAPI;
}
