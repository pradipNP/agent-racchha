import { contextBridge } from "electron";

contextBridge.exposeInMainWorld("racchha", {
  platform: process.platform,
});
