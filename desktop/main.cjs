const {
  app,
  BrowserWindow,
  shell,
  Menu,
  nativeImage,
  ipcMain,
} = require("electron");
const path = require("node:path");
const fs = require("node:fs");
const { pathToFileURL } = require("node:url");
app.setName("DataZone");
const primary = app.requestSingleInstanceLock();
if (!primary) app.quit();
let win;
let serverOrigin;
const chooser = path.join(__dirname, "connect.html");
const chooserURL = pathToFileURL(chooser).href;
const dev = process.env.DATAZONE_DEV === "1";
function normalizeServer(value) {
  const u = new URL(value.trim());
  if (
    u.username ||
    u.password ||
    u.search ||
    u.hash ||
    !["", "/"].includes(u.pathname)
  )
    throw new Error("请输入没有路径、参数或密码的服务器地址");
  const local = ["localhost", "127.0.0.1", "[::1]"].includes(u.hostname);
  if (u.protocol !== "https:" && !(local && u.protocol === "http:"))
    throw new Error("远程服务器必须使用 HTTPS；仅本机允许 HTTP");
  return u.origin;
}
function preferences() {
  return path.join(app.getPath("userData"), "connection.json");
}
async function connect(origin) {
  origin = normalizeServer(origin);
  const response = await fetch(origin + "/api/auth/status", {
    signal: AbortSignal.timeout(10000),
    redirect: "error",
  });
  const state = await response.json();
  if (
    !response.ok ||
    typeof state.initialized !== "boolean" ||
    typeof state.demo !== "boolean"
  )
    throw new Error("该地址没有返回有效的 DataZone 服务");
  fs.mkdirSync(app.getPath("userData"), { recursive: true });
  fs.writeFileSync(preferences(), JSON.stringify({ server: origin }), {
    mode: 0o600,
  });
  serverOrigin = origin;
  await win.loadURL(origin);
}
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
      preload: path.join(__dirname, "preload.cjs"),
      nodeIntegration: false,
      contextIsolation: true,
      sandbox: true,
      webSecurity: true,
    },
  });
  win.webContents.session.setPermissionRequestHandler(
    (_contents, permission, done) =>
      done(permission === "clipboard-sanitized-write"),
  );
  win.webContents.setWindowOpenHandler(({ url }) => {
    if (url.startsWith("https://")) void shell.openExternal(url);
    return { action: "deny" };
  });
  win.webContents.on("will-navigate", (event, url) => {
    if (url !== chooserURL && new URL(url).origin !== serverOrigin)
      event.preventDefault();
  });
  win.webContents.on("will-redirect", (event, url) => {
    if (new URL(url).origin !== serverOrigin) event.preventDefault();
  });
  win.webContents.on(
    "did-fail-load",
    (_event, code, _description, _url, mainFrame) => {
      if (mainFrame && code !== -3 && !win.isDestroyed()) {
        serverOrigin = undefined;
        void win.loadFile(chooser);
      }
    },
  );
  if (dev) {
    serverOrigin = "http://127.0.0.1:15173";
    void win.loadURL(serverOrigin);
  } else {
    void win.loadFile(chooser);
  }
}
ipcMain.handle("datazone:connection", async (event, value) => {
  if (
    !win ||
    event.sender !== win.webContents ||
    event.senderFrame?.url !== chooserURL
  )
    throw new Error("不允许从此页面修改服务器连接");
  if (value === undefined) {
    try {
      return JSON.parse(fs.readFileSync(preferences(), "utf8")).server || "";
    } catch {
      return "";
    }
  }
  try {
    await connect(value);
    return { ok: true };
  } catch (e) {
    return { ok: false, error: e.message };
  }
});
app.on("second-instance", () => {
  if (win) {
    if (win.isMinimized()) win.restore();
    win.show();
    win.focus();
  }
});
if (primary)
  app.whenReady().then(() => {
    if (
      process.platform === "darwin" &&
      fs.existsSync(path.join(__dirname, "icon.png"))
    )
      app.dock.setIcon(
        nativeImage.createFromPath(path.join(__dirname, "icon.png")),
      );
    Menu.setApplicationMenu(
      Menu.buildFromTemplate([
        {
          label: "DataZone",
          submenu: [
            { role: "about" },
            {
              label: "连接其他服务器",
              click: () => {
                serverOrigin = undefined;
                void win.loadFile(chooser);
              },
            },
            { type: "separator" },
            { role: "hide" },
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
