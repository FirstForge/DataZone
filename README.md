<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="frontend/public/logo-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="frontend/public/logo-light.svg">
  <img src="frontend/public/logo-light.svg" alt="DataZone Logo" width="128" height="128">
</picture>

# DataZone

**简体中文** · [English](README.en.md) · [繁體中文](README.zh-TW.md) · [日本語](README.ja.md)

**让知识，彼此连接。**

</div>

DataZone 是面向个人与团队的智能知识库：整理资料、围绕有权访问的内容提问、核对回答出处，并探索资料之间的知识关系。

当前正在从 Mac 本地开发预览版升级为**团队自部署＋浏览器与桌面客户端连接**的第一阶段版本。本阶段已加入正式账号、团队邀请与完整部署；它仍需在你的目标机器与模型供应商上验收，不应把功能实现等同于生产验证完成。

## 当前能力

| 能力 | 当前范围 |
|---|---|
| 账号 | 首次初始化管理员、密码登录、邀请加入、修改与重置密码、停用及会话撤销；第一阶段不依赖邮件 |
| 团队 | 所有者、管理员、查阅员；团队邀请、角色调整、移除和所有权转让；实例账号维护与资料权限分开 |
| 资料 | 创建知识库、上传文件、粘贴文字、导入公开网页、处理状态、审核和原文查看 |
| 问答 | 多种模型协议、按授权范围检索、来源引用、会话管理、可选联网补充 |
| 图谱 | 带出处的规则关系提取、图谱查询、局部与全图探索；尚非完整语义 GraphRAG |
| 部署 | 网页、API、独立任务进程、MySQL、Neo4j 和 HTTPS 反向代理；备份、恢复与维护命令 |

## 团队自部署

准备 Docker Engine、Compose v2、Python 3，以及公开部署使用的域名。执行：

```sh
python3 scripts/server.py prepare --url https://knowledge.example.com
python3 scripts/server.py check
docker compose --env-file infra/server/.env -f infra/server/compose.yaml up -d --build
```

把域名替换为自己的地址。本机体验可使用 `prepare --url http://localhost:8080`。打开服务器地址，使用服务器生成的初始化密钥建立管理员账号。在“设置 → 模型与 API”配置并明确启用模型，再导入资料并提问。

完整步骤、初始化密钥读取、邀请、旧资料迁移、备份恢复和升级见[自部署与维护说明](docs/项目说明/自部署与维护说明.md)。主密钥必须单独备份，不进入源码或镜像。

## 桌面端与本机开发

正式桌面客户端打开后填写服务器地址，与浏览器使用相同账号和资料。它不再自动寻找源码目录、Python 或本机数据库。当前 Mac 打包入口为 `npm run package:mac`；签名、公证及其他平台分发仍需完善。

开发完整本地环境：准备 Node.js 22.12+、Python 3.13 和 Docker，运行：

```sh
python3 scripts/setup.py
./scripts/start.sh
```

旧演示实例升级前须备份并转换账号；不会自动把旧资料分配给新账号。默认不开放演示登录；演示模式必须使用独立数据环境。

## 技术与目录

React、TypeScript、Vite 提供共享界面；Electron 提供桌面窗口；FastAPI 与 SQLAlchemy 处理业务；MySQL 保存业务事实，Neo4j 保存可重建的知识关系。

| 目录 | 内容 |
|---|---|
| `frontend` | 工作台、业务页面、账号入口、模型配置、图谱及界面测试 |
| `desktop` | 服务器连接页、桌面窗口、安全隔离与打包 |
| `backend` | 数据模型、账号、团队、授权、业务路由、资料任务与数据库迁移 |
| `infra` | 完整服务器部署、本地数据库与隔离测试容器 |
| `scripts` | 开发初始化、启动、隔离测试及备份恢复 |
| `docs` | 当前说明、设计决策、历史规划、示例资料和验收记录 |

原 SwiftUI 初始工程保留为历史样例，当前不是应用入口。

## 开发与验证

```sh
npm test
npm run build
.venv/bin/python scripts/test_backend.py
```

界面完整验证与开发流程见[开发与测试说明](docs/项目说明/开发与测试说明.md)。后端测试必须使用隔离脚本，不对正常使用的数据库直接运行。模型测试使用本地模拟服务，不代表已经实测全部真实付费供应商。

本 README 提供四种语言；以下详细文档与贡献指南目前以简体中文维护。

欢迎先阅读[贡献指南](CONTRIBUTING.md)。完整文档入口为[文档总览](docs/文档总览.md)。

## 当前限制

- 文件支持 TXT、Markdown、CSV、JSON、文字型 PDF 和公开网页；复杂 Office、扫描件识别与音视频转写尚未完成。
- 检索仍以关键词和规则关系为主，长文分段、语义召回、精确引用与质量评测属于下一批。
- 权限目前按知识库划分；资料版本、回收站、文件夹权限、分享、图谱纠错和流式回答仍待完善。
- 正式安装分发、Windows、Apple Silicon、公开域名证书与不同服务器环境需要分别验证。
- 开源许可证与公开发布尚未确定；当前未自动写入许可证或发布代码。
