# AI WhatsApp Insight Platform

AI WhatsApp Insight Platform is a local-first web app for importing WhatsApp chat exports, analyzing conversation activity, and generating operational insight reports.

The app is split into a FastAPI backend and a Vite React frontend. It uses local SQLite storage by default and keeps uploaded chat files on the local machine.

## Features

- Import WhatsApp `.txt` exports and `.zip` archives.
- View imports, messages, sender statistics, time trends, keywords, and risk views.
- Filter messages by sender, keyword, type, and date range.
- Export reports as JSON, CSV, Excel, PDF, and Markdown.
- Optional OpenRouter-powered AI analysis when `OPENROUTER_API_KEY` is configured.

## Project Structure

```text
ai-whatsapp-insight-platform/
  backend/
    app/
    sample_data/
    requirements.txt
  config/
  frontend/
    src/
    package.json
  start.ps1
  stop.ps1
```

Runtime-only folders such as `backend/data/`, `backend/uploads_ai_whatsapp_insight/`, `backend/.venv/`, `frontend/node_modules/`, and `frontend/dist/` are intentionally ignored by Git.

## Requirements

- Node.js 20 or newer
- Python 3.12 or newer
- PowerShell on Windows for the bundled start/stop scripts

## Environment

Copy `.env.example` to `.env` when you need AI provider configuration:

```powershell
Copy-Item .env.example .env
```

`OPENROUTER_API_KEY` is optional. Without it, local parsing, analytics, filtering, and exports still work, while provider-backed AI generation is disabled.

## Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8721 --reload
```

Backend API prefix:

```text
http://localhost:8721/api/ai-whatsapp-insight/v1
```

## Frontend

```powershell
cd frontend
npm install
npm run build
npm run dev -- --host localhost --port 5179 --strictPort
```

Frontend URL:

```text
http://localhost:5179/ai-whatsapp-insight
```

## One-Click Local Start

On Windows, from the project root:

```powershell
.\start.ps1
```

Or double-click:

```text
start_app.bat
```

To stop local services:

```powershell
.\stop.ps1
```

Or double-click:

```text
stop_app.bat
```

## Sample Data

Sample WhatsApp exports for local testing are available in:

```text
backend/sample_data/
```

## 中文使用指南

中文版使用指南见 `USER_GUIDE_ZH.md`。

## Security Notes

- Do not commit `.env`, uploaded chat exports, generated reports, local databases, virtual environments, or dependency folders.
- Uploaded chat data may contain personal information. Review data handling requirements before sharing, deploying, or publishing derived reports.
- AI provider calls may transmit chat content to the configured provider. Enable them only when that is acceptable for your data.

## License

This project is licensed under the MIT License. See `LICENSE`.
