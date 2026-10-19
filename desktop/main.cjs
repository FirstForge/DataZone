const { app, BrowserWindow, shell, Menu, nativeImage } = require("electron");
const path = require("node:path");
app.setName("DataZone");
if (!app.requestSingleInstanceLock()) app.quit();
app.on("second-instance", () => {
  if (win) {
    if (win.isMinimized()) win.restore();
    win.show();
    win.focus();
  }
});
const dev = process.env.DATAZONE_DEV === "1";
let win;
function createWindow() {
  win = new BrowserWindow({
    width: 1440,
    height: 940,
    minWidth: 900,
    minHeight: 650,
    title: "DataZone",
    titleBarStyle: "hiddenInset",
    trafficLightPosition: { x: 16, y: 12 },
    backgroundColor: "#181818",
    webPreferences: {
      nodeIntegration: false,
      contextIsolation: true,
      sandbox: true,
      webSecurity: true,
    },
  });
  win.webContents.session.setPermissionRequestHandler(
    (_webContents, permission, callback) =>
      callback(permission === "clipboard-sanitized-write"),
  );
  if (dev) win.loadURL("http://127.0.0.1:15173");
  else win.loadFile(path.join(__dirname, "../frontend/dist/index.html"));
  win.webContents.setWindowOpenHandler(({ url }) => {
    if (url.startsWith("https://")) shell.openExternal(url);
    return { action: "deny" };
  });
  win.webContents.on("will-navigate", (event, url) => {
    if (!url.startsWith(dev ? "http://127.0.0.1:15173" : "file://"))
      event.preventDefault();
  });
  if (process.env.DATAZONE_SCREENSHOT) {
    win.webContents.on("did-finish-load", () =>
      setTimeout(async () => {
        const img = await win.webContents.capturePage();
        require("node:fs").writeFileSync(
          process.env.DATAZONE_SCREENSHOT,
          img.toPNG(),
        );
      }, 10000),
    );
  }
}
app.whenReady().then(async () => {
  try {
    await require("./services.cjs").ensureServices();
  } catch (error) {
    console.error(error.message);
  }
  if (process.platform === "darwin") {
    const icon = path.join(__dirname, "icon.png");
    if (require("node:fs").existsSync(icon))
      app.dock.setIcon(nativeImage.createFromPath(icon));
  }
  Menu.setApplicationMenu(
    Menu.buildFromTemplate([
      {
        label: "DataZone",
        submenu: [
          { role: "about" },
          { type: "separator" },
          { role: "hide" },
          { role: "hideOthers" },
          { type: "separator" },
          { role: "quit" },
        ],
      },
      {
        label: "编辑",
        submenu: [
          { role: "undo" },
          { role: "redo" },
          { type: "separator" },
          { role: "cut" },
          { role: "copy" },
          { role: "paste" },
          { role: "selectAll" },
        ],
      },
      {
        label: "窗口",
        submenu: [
          { role: "minimize" },
          { role: "zoom" },
          { role: "front" },
          { role: "togglefullscreen" },
        ],
      },
    ]),
  );
  createWindow();
  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });
});
app.on("window-all-closed", () => {
  if (process.platform !== "darwin") app.quit();
});
