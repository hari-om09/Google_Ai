"""alerts.py — Bot alert history"""
from fastapi import APIRouter
router = APIRouter()
_alert_log = []   # In production, backed by Firestore

@router.get("/")
async def get_alerts():
    return {"alerts": _alert_log[-50:]}   # last 50 alerts
