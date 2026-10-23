const { contextBridge, ipcRenderer } = require("electron");
contextBridge.exposeInMainWorld("datazoneConnection", {
  previous: () => ipcRenderer.invoke("datazone:connection"),
  connect: (address) => ipcRenderer.invoke("datazone:connection", address),
});
