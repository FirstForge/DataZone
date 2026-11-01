<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="frontend/public/logo-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="frontend/public/logo-light.svg">
  <img src="frontend/public/logo-light.svg" alt="DataZone 標誌" width="128" height="128">
</picture>

# DataZone

[简体中文](README.md) · [English](README.en.md) · **繁體中文** · [日本語](README.ja.md)

**讓知識，彼此連結。**

</div>

DataZone 是為個人與團隊打造的智慧知識庫：整理資料、針對有權存取的內容提問、核對回答來源，並探索資料之間的知識關係。

目前正從 Mac 本機開發預覽版升級為**團隊自行部署＋瀏覽器與桌面用戶端連線**的第一階段版本。本階段已加入正式帳號、團隊邀請與完整部署；仍需在你的目標電腦與模型供應商上驗收，不應將功能實作等同於正式環境驗證完成。

## 目前能力

| 能力 | 目前範圍 |
|---|---|
| 帳號 | 首次初始化管理員、密碼登入、邀請加入、修改與重設密碼、停用及工作階段撤銷；第一階段不依賴電子郵件 |
| 團隊 | 擁有者、管理員、查閱者；團隊邀請、角色調整、移除與擁有權轉移；執行個體的帳號維護與資料權限分開 |
| 資料 | 建立知識庫、上傳檔案、貼上文字、匯入公開網頁、處理狀態、審核與原文檢視 |
| 問答 | 多種模型協定、依授權範圍檢索、來源引用、對話管理、可選的網路搜尋補充 |
| 圖譜 | 附來源的規則關係擷取、圖譜查詢、局部與全圖探索；尚非完整語意 GraphRAG |
| 部署 | 網頁、API、獨立背景工作行程、MySQL、Neo4j 與 HTTPS 反向代理；備份、還原與維護指令 |

## 團隊自行部署

準備 Docker Engine、Compose v2、Python 3，以及公開部署使用的網域。執行：

```sh
python3 scripts/server.py prepare --url https://knowledge.example.com
python3 scripts/server.py check
docker compose --env-file infra/server/.env -f infra/server/compose.yaml up -d --build
```

將網域替換為自己的位址。本機體驗可使用 `prepare --url http://localhost:8080`。開啟伺服器位址，使用伺服器產生的初始化金鑰建立管理員帳號。在「設定 → 模型與 API」設定並明確啟用模型，再匯入資料與提問。

完整步驟、初始化金鑰讀取、邀請、舊資料移轉、備份還原與升級見[自行部署與維護說明](docs/项目说明/自部署与维护说明.md)。主金鑰必須單獨備份，不加入原始碼或映像檔。

## 桌面版與本機開發

正式桌面用戶端開啟後填寫伺服器位址，與瀏覽器使用相同帳號與資料。不再自動尋找原始碼目錄、Python 或本機資料庫。目前 Mac 封裝入口為 `npm run package:mac`；簽署、公證及其他平台發行仍需完善。

開發完整本機環境：準備 Node.js 22.12+、Python 3.13 與 Docker，執行：

```sh
python3 scripts/setup.py
./scripts/start.sh
```

舊示範執行個體升級前須備份並轉換帳號；不會自動將舊資料分配給新帳號。預設不開放示範登入；示範模式必須使用獨立資料環境。

## 技術與目錄

React、TypeScript、Vite 提供共用介面；Electron 提供桌面視窗；FastAPI 與 SQLAlchemy 處理業務；MySQL 儲存業務事實，Neo4j 儲存可重建的知識關係。

| 目錄 | 內容 |
|---|---|
| `frontend` | 工作台、業務頁面、帳號入口、模型設定、圖譜與介面測試 |
| `desktop` | 伺服器連線頁、桌面視窗、安全隔離與封裝 |
| `backend` | 資料模型、帳號、團隊、授權、業務路由、資料工作與資料庫移轉 |
| `infra` | 完整伺服器部署、本機資料庫與隔離測試容器 |
| `scripts` | 開發初始化、啟動、隔離測試與備份還原 |
| `docs` | 目前說明、設計決策、歷史規劃、範例資料與驗收紀錄 |

原 SwiftUI 初始專案保留為歷史範例，目前不是應用程式入口。

## 開發與驗證

```sh
npm test
npm run build
.venv/bin/python scripts/test_backend.py
```

介面完整驗證與開發流程見[開發與測試說明](docs/项目说明/开发与测试说明.md)。後端測試必須使用隔離指令碼，不對正常使用的資料庫直接執行。模型測試使用本機模擬服務，不代表已實測全部真實付費供應商。

本 README 提供四種語言；詳細文件與貢獻指南目前以簡體中文維護。

歡迎先閱讀[貢獻指南](CONTRIBUTING.md)。完整文件入口為[文件總覽](docs/文档总览.md)。

## 目前限制

- 檔案支援 TXT、Markdown、CSV、JSON、文字型 PDF 與公開網頁；複雜 Office、掃描檔辨識與影音轉錄尚未完成。
- 檢索仍以關鍵字與規則關係為主，長文分段、語意召回、精確引用與品質評測屬於下一批。
- 權限目前依知識庫劃分；資料版本、資源回收筒、資料夾權限、分享、圖譜修正與串流回答仍待完善。
- 正式安裝套件發行、Windows、Apple Silicon、公開網域憑證與不同伺服器環境需要分別驗證。
- 開源授權條款與公開發布尚未確定；目前未自動加入授權條款或發布程式碼。
