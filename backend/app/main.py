from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import Base, engine, SessionLocal
from app.config import settings
from app.routers import hcp, interactions, chat
from app import models

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="AI-First CRM — HCP Module API",
    description="Log Interaction Screen backend: structured form + LangGraph conversational agent.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(hcp.router)
app.include_router(interactions.router)
app.include_router(chat.router)


@app.get("/")
def root():
    return {"status": "ok", "service": "hcp-crm-backend"}


@app.on_event("startup")
def seed_demo_data():
    """Seeds a couple of demo HCPs on first run so the UI has something to select."""
    db = SessionLocal()
    try:
        if db.query(models.HCP).count() == 0:
            demo_hcps = [
                models.HCP(name="Dr. Anjali Mehta", specialty="Cardiology",
                           institution="Fortis Hospital", city="Delhi", tier="A"),
                models.HCP(name="Dr. Rohan Mehta", specialty="Endocrinology",
                           institution="AIIMS", city="Delhi", tier="B"),
                models.HCP(name="Dr. Sarah Chen", specialty="Oncology",
                           institution="Apollo Cancer Centre", city="Chennai", tier="A"),
                models.HCP(name="Dr. James Okafor", specialty="Neurology",
                           institution="Manipal Hospital", city="Bengaluru", tier="B"),
            ]
            db.add_all(demo_hcps)
            db.commit()
    finally:
        db.close()
