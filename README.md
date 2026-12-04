# ASTRON — Personal Intelligence Workspace

ASTRON is a mobile-first personal assistant dashboard foundation. The UI uses a glass-style command-centre layout inspired by the interaction and visual language of the MIT-licensed JARVIS Admin Dashboard project, while using ASTRON's own identity and interface.

## Current foundation

- Responsive dashboard with Overview, Conversation, Memory, Projects, Learning, Developer Mode and Settings.
- Local browser storage for prototype conversations, notes and projects.
- Browser speech input when supported, plus optional browser speech output.
- Python FastAPI service scaffold with SQLite persistence for memories and conversations.
- Optional OpenAI-compatible chat provider configured only through server environment variables.

## Run the dashboard

Install Node.js, then:

```bash
npm install
npm run dev
```

## Run the Python API

Python 3.10+:

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate
pip install -r requirements.txt
uvicorn backend.main:app --reload
```

The API health endpoint is `/api/health`. Set the variables in `.env.example` in your server environment to enable real AI responses. Never commit API keys.

## Important boundaries

This is a foundation build, not a fully connected phone assistant. The preview does not yet have an AI provider connected. Phone controls, background wake-word activation, native notifications, and Android permissions require a native Android layer and explicit user permission. The Python service must be deployed separately to become available to the public preview.

## Design inspiration and attribution

The dashboard's visual direction and component ideas are informed by [JARVIS Admin Dashboard](https://github.com/fls-dev/JARVIS_Admin_Dashboard), Copyright (c) fls-dev, MIT License. ASTRON is a separate project and is not affiliated with or endorsed by the original authors. See [LICENSE-ATTRIBUTION.md](LICENSE-ATTRIBUTION.md).
