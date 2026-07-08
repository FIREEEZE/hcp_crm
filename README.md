# AI-First CRM — HCP Module: Log Interaction Screen

An AI-first "Log Interaction" screen for a pharma CRM's Healthcare
Professional (HCP) module. Field reps can log an interaction two ways:

- **Structured form** — dropdowns, chip inputs, date pickers.
- **Chat with AI** — describe what happened in plain language; a **LangGraph**
  agent backed by **Groq (`gemma2-9b-it`, with `llama-3.3-70b-versatile` as
  fallback)** extracts the structured fields, resolves the HCP, asks for
  confirmation, and logs it.

Both paths share the same backend tools, so every record — however it was
captured — is validated, summarized, and compliance-screened the same way.

📄 **Read [`docs/CONCEPTUAL_DESIGN.md`](docs/CONCEPTUAL_DESIGN.md) for the full
write-up on the LangGraph agent's role and its 5+ tools** (Log Interaction,
Edit Interaction, Lookup HCP, Fetch Interaction History, Schedule Follow-up,
Compliance Check).

---

## Architecture

```
frontend/  React 18 + Redux Toolkit (Vite)
             ├─ Form mode  -> POST /api/interactions
             └─ Chat mode  -> POST /api/chat   (LangGraph agent, one turn per call)

backend/   FastAPI
             ├─ app/routers/         REST endpoints (hcps, interactions, chat)
             ├─ app/agent/graph.py   LangGraph StateGraph (the conversational agent)
             ├─ app/agent/tools.py   Log / Edit / Lookup HCP / History / Follow-up / Compliance
             ├─ app/agent/llm.py     Groq client wrapper (gemma2-9b-it + fallback)
             ├─ app/models.py        SQLAlchemy models (HCP, Interaction, AuditLog)
             └─ app/database.py      Postgres/MySQL/SQLite via DATABASE_URL
```

**Tech stack:** React + Redux · FastAPI · LangGraph · Groq LLMs · Postgres/
MySQL (SQLAlchemy) · Google Inter font.

---

## Prerequisites

- Python 3.11+
- Node.js 18+
- A free [Groq API key](https://console.groq.com/keys)
- A Postgres or MySQL instance — **or** just use SQLite for a zero-setup local
  demo (default).

---

## 1. Backend setup

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# then edit .env and set:
#   GROQ_API_KEY=your_key_here
#   DATABASE_URL=sqlite:///./hcp_crm.db          (zero-setup default)
#   -- or, for real Postgres --
#   DATABASE_URL=postgresql+psycopg2://hcp_crm:hcp_crm@localhost:5432/hcp_crm

uvicorn app.main:app --reload --port 8000
```

The API is now at `http://localhost:8000` (interactive docs at `/docs`). On
first startup it auto-creates tables and seeds 4 demo HCPs.

**Optional — run Postgres via Docker instead of SQLite:**
```bash
docker compose up -d          # from the repo root
# then set DATABASE_URL=postgresql+psycopg2://hcp_crm:hcp_crm@localhost:5432/hcp_crm in backend/.env
```

## 2. Frontend setup

```bash
cd frontend
npm install
cp .env.example .env           # VITE_API_BASE_URL=http://localhost:8000
npm run dev
```

Open `http://localhost:3000`.

---

## Using the app

1. Pick an HCP from the left rail (4 demo HCPs are seeded, including two
   named "Mehta" on purpose — try it to see the agent disambiguate).
2. **Form mode:** fill in the structured fields and click **Log interaction**.
3. **Chat mode:** click one of the example prompts, or type your own, e.g.:
   > "Met Dr. Mehta today, 20 min visit, discussed the new dosing study for
   > Drug A, went well, need to send the Phase III reprint next week."

   The agent will:
   - extract structured fields via the LLM,
   - ask which "Dr. Mehta" you mean if there's more than one match,
   - show a draft "chart note" summary,
   - wait for you to say **"yes"** (or tell it what to change) before saving.
4. Any interaction logged via chat also shows up instantly in the "Recent
   Interactions" panel and is queryable via the form/API — same database,
   same audit trail either way.

---

## Key API endpoints

| Method | Path                      | Purpose                                 |
|--------|---------------------------|------------------------------------------|
| GET    | `/api/hcps`                | List/search HCPs                         |
| POST   | `/api/interactions`         | Log interaction (structured form path)   |
| PATCH  | `/api/interactions/{id}`    | Edit a logged interaction (form path)     |
| POST   | `/api/chat`                 | One turn of the LangGraph chat agent     |

Full interactive schema: `http://localhost:8000/docs`.

---

## Notes on design decisions

- **Human-in-the-loop by design.** The LangGraph agent never writes a new
  interaction without an explicit "yes" from the rep — it always stops at a
  clarification question or a confirmation summary and waits for the next
  request. See `docs/CONCEPTUAL_DESIGN.md` for the full graph diagram.
- **Session state** for chat is kept in-memory (`app/routers/chat.py`) for
  simplicity in this assignment; in production, swap it for a LangGraph
  checkpointer backed by the same Postgres instance so it survives restarts
  and works across multiple backend workers.
- **Database:** the code targets Postgres/MySQL via `DATABASE_URL` (SQLAlchemy
  supports both with matching connection strings — see `.env.example`).
  SQLite is enabled by default purely so a reviewer can run this in under a
  minute with zero external services.
- **Compliance flagging** is a simple keyword scan for this assignment; the
  code is structured so it's a single function (`compliance_check_tool`) to
  swap for a proper LLM-based policy classifier later.

---

## Repo layout

```
.
├── backend/                      # FastAPI + LangGraph agent
├── frontend/                     # React + Redux (Vite)
├── docs/CONCEPTUAL_DESIGN.md     # Written deliverable: agent role + tools
├── docker-compose.yml             # Optional local Postgres
└── README.md                     # This file
```
