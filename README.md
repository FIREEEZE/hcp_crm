# AI-First CRM — HCP Module: Log Interaction Screen

An **AI-driven-only** "Log Interaction" screen for a pharma CRM's Healthcare
Professional (HCP) module. There is no manual form-filling: the rep describes
what happened in plain language in the chat panel on the right; a
**LangGraph** agent backed by **Groq (`gemma2-9b-it`, with
`llama-3.3-70b-versatile` as fallback)** extracts the structured fields,
resolves the HCP, asks for confirmation, and logs it. The panel on the left is
a live, read-only reflection of that draft — it fills in as the conversation
progresses, it is never typed into directly.

Every record is still validated, summarized, and compliance-screened by the
same backend tools regardless of exactly how the conversation unfolded.

📄 **Read [`docs/CONCEPTUAL_DESIGN.md`](docs/CONCEPTUAL_DESIGN.md) for the full
write-up on the LangGraph agent's role and its 5+ tools** (Log Interaction,
Edit Interaction, Lookup HCP, Fetch Interaction History, Schedule Follow-up,
Compliance Check).

---

## Architecture

```
frontend/  React 18 + Redux Toolkit (Vite)
             ├─ Left panel   read-only summary, driven entirely by chat state
             └─ Right panel  chat -> POST /api/chat  (LangGraph agent, one turn per call)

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
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

copy .env.example .env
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
copy .env.example .env           # VITE_API_BASE_URL=http://localhost:8000
npm run dev
```

Open `http://localhost:3000`.

---

## Using the app

Type into the **AI Assistant** panel on the right, e.g.:
> "Met Dr. Mehta today, 20 min visit, discussed the new dosing study for
> Drug A, went well, need to send the Phase III reprint next week."

The agent will:
- extract structured fields via the LLM (Groq `gemma2-9b-it`),
- ask which "Dr. Mehta" you mean if there's more than one match (4 demo HCPs
  are seeded, including two named "Mehta" on purpose so you can see this),
- fill in the **Log HCP Interaction** panel on the left live as it learns more,
- show a draft summary and wait for you to say **"yes"** (or tell it what to
  change) before saving anything.

There is no manual data entry point on this screen — every field on the left
is disabled/read-only by design, since the brief calls for an AI-driven-only
interaction log. The structured REST endpoints (`POST /api/interactions`,
`PATCH /api/interactions/{id}`) still exist in the backend and are exercised
internally by the agent's `log_interaction_tool` / `edit_interaction_tool`, and
remain available for other integrations (e.g. a manager-facing review UI).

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
