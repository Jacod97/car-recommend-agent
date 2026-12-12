const { app, BrowserWindow, session } = require("electron");

function createWindow() {
  const mainWindow = new BrowserWindow({
    width: 1440,
    height: 900,
    minWidth: 1100,
    minHeight: 700,
    title: "차 뭐사징?",
    backgroundColor: "#f4f5f7",
    webPreferences: {
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });
  // 백엔드(uv run uvicorn backend.api.main:app)가 화면과 API를 같은 주소로 연다
  mainWindow.loadURL(process.env.APP_URL ?? "http://localhost:8000/app/index.html");
}

app.whenReady().then(async () => {
  // 화면 파일을 고친 뒤 예전 스크립트가 캐시에서 나오지 않도록 켤 때마다 비운다
  await session.defaultSession.clearCache();
  createWindow();
  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") app.quit();
});
