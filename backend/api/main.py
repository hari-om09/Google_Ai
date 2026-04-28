"""
StreamGuard Nexus — FastAPI Application Entry Point
Wires together all three pillars: Fingerprint, Graph Engine, Tarpit
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import structlog

from api.routes import stream, viewers, alerts, tarpit, health
from utils.config import settings

log = structlog.get_logger()

app = FastAPI(
    title="StreamGuard Nexus",
    description="Real-time decentralized cybersecurity engine for live sports media",
    version="1.0.0",
    docs_url="/api/docs",
)

# ── CORS (allow React dev server) ──────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "https://streamguard.app"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ────────────────────────────────────────────────────────────────
app.include_router(health.router,   prefix="/api",          tags=["Health"])
app.include_router(stream.router,   prefix="/api/stream",   tags=["Stream"])
app.include_router(viewers.router,  prefix="/api/viewers",  tags=["Viewers"])
app.include_router(alerts.router,   prefix="/api/alerts",   tags=["Alerts"])
app.include_router(tarpit.router,   prefix="/api/tarpit",   tags=["Tarpit"])

@app.on_event("startup")
async def startup():
    log.info("StreamGuard Nexus starting", project=settings.GCP_PROJECT_ID)

@app.on_event("shutdown")
async def shutdown():
    log.info("StreamGuard Nexus shutting down")
