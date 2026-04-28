"""health.py — Health check for Cloud Run"""
from fastapi import APIRouter
from datetime import datetime
router = APIRouter()

@router.get("/health")
async def health():
    return {"status": "ok", "service": "StreamGuard Nexus", "ts": datetime.utcnow().isoformat()}
