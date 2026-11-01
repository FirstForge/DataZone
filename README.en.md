<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="frontend/public/logo-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="frontend/public/logo-light.svg">
  <img src="frontend/public/logo-light.svg" alt="DataZone Logo" width="128" height="128">
</picture>

# DataZone

[简体中文](README.md) · **English** · [繁體中文](README.zh-TW.md) · [日本語](README.ja.md)

**Let knowledge connect.**

</div>

DataZone is an intelligent knowledge base for individuals and teams: organize documents, ask questions about content you can access, check answer sources, and explore connections between documents.

The project is moving from a local Mac development preview to the first phase of **team self-hosting with browser and desktop client access**. Formal accounts, team invitations, and full deployment have been added. Validation on your target machine and model provider is still required; implementation does not mean production validation is complete.

## Current capabilities

| Capability | Current scope |
|---|---|
| Accounts | Initial administrator setup, password login, invitations, password changes and resets, disabling accounts, and revoking sessions; no email service required in this phase |
| Teams | Owners, administrators, and readers; invitations, role changes, member removal, and ownership transfer; instance account administration is separate from document access permissions |
| Documents | Knowledge base creation, file uploads, pasted text, public web page imports, processing status, review, and original text viewing |
| Q&A | Multiple model protocols, permission-aware retrieval, source citations, conversation management, and optional web search supplementation |
| Graph | Rule-based relationship extraction with sources, graph queries, and local/full graph exploration; not a complete semantic GraphRAG system |
| Deployment | Web app, API, separate worker process, MySQL, Neo4j, HTTPS reverse proxy, and backup, restore, and maintenance commands |

## Team self-hosting

Prepare Docker Engine, Compose v2, Python 3, and a domain for public deployment. Run:

```sh
python3 scripts/server.py prepare --url https://knowledge.example.com
python3 scripts/server.py check
docker compose --env-file infra/server/.env -f infra/server/compose.yaml up -d --build
```

Replace the domain with your own address. For a local trial, use `prepare --url http://localhost:8080`. Open the server address and use its generated setup key to create an administrator account. Configure and explicitly enable a model in Settings → Models & API, then import documents and ask questions.

See the [self-hosting and maintenance guide](docs/项目说明/自部署与维护说明.md) for full instructions, reading the setup key, invitations, legacy data migration, backup, restore, and upgrades. Back up the master key separately; do not include it in source code or images.

## Desktop client and local development

Open the desktop client and enter the server address. It uses the same accounts and documents as the browser and no longer automatically searches for a source directory, Python, or a local database. The current Mac packaging command is `npm run package:mac`; signing, notarization, and distribution on other platforms still need work.

For a complete local development environment, prepare Node.js 22.12+, Python 3.13, and Docker, then run:

```sh
python3 scripts/setup.py
./scripts/start.sh
```

Back up and convert accounts before upgrading an old demo instance. Old documents are not automatically assigned to new accounts. Demo login is disabled by default; demo mode must use a separate data environment.

## Technology and directories

React, TypeScript, and Vite provide the shared interface; Electron provides desktop windows; FastAPI and SQLAlchemy handle business logic; MySQL stores business facts, and Neo4j stores rebuildable knowledge relationships.

| Directory | Contents |
|---|---|
| `frontend` | Workbench, business pages, account entry points, model settings, graph, and UI tests |
| `desktop` | Server connection page, desktop windows, security isolation, and packaging |
| `backend` | Data models, accounts, teams, authorization, routes, document tasks, and database migrations |
| `infra` | Full server deployment, local databases, and isolated test containers |
| `scripts` | Development setup, startup, isolated tests, backup, and restore |
| `docs` | Current guides, design decisions, historical plans, sample documents, and validation records |

The original SwiftUI project is retained as a historical sample and is not the current application entry point.

## Development and validation

```sh
npm test
npm run build
.venv/bin/python scripts/test_backend.py
```

See the [development and testing guide](docs/项目说明/开发与测试说明.md) for full UI validation and development workflows. Backend tests must use the isolation script, never a database in normal use. Model tests use a local mock service and do not establish that all real paid providers have been tested.

This README is available in four languages. Detailed documentation and the contribution guide are currently maintained in Simplified Chinese.

Please read the [contribution guide](CONTRIBUTING.md) first. The [documentation index](docs/文档总览.md) is the entry point for all documentation.

## Current limitations

- Files support TXT, Markdown, CSV, JSON, text-based PDF, and public web pages; complex Office documents, scanned document recognition, and audio/video transcription are not yet complete.
- Retrieval still mainly uses keywords and rule-based relationships. Long-document segmentation, semantic retrieval, precise citations, and quality evaluation are planned for the next phase.
- Permissions are currently assigned by knowledge base. Document versions, recycle bins, folder permissions, sharing, graph corrections, and streaming answers still need work.
- Official installer distribution, Windows, Apple Silicon, public domain certificates, and different server environments require separate validation.
- The open-source license and public release are undecided; no license has been automatically added and no code has been published as part of this work.
