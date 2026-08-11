/// <reference types="vite/client" />

interface RacchhaBridge {
  platform: NodeJS.Platform;
}

declare global {
  interface Window {
    racchha?: RacchhaBridge;
  }
}

export {};
