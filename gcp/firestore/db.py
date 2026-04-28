"""
GCP Firestore wrapper.
Persists: viewer sessions, bot alerts, and Merkle audit logs.

Collections:
  viewer_sessions/{session_id}
  bot_alerts/{alert_id}
  merkle_logs/{stream_id}/{frame_index}
"""

from __future__ import annotations
from datetime import datetime
from typing import Optional

import structlog
from google.cloud import firestore

from models.schemas import ViewerSession, BotAlert
from utils.config import settings

log = structlog.get_logger(__name__)


def _client() -> firestore.AsyncClient:
    return firestore.AsyncClient(project=settings.GCP_PROJECT_ID)


# ── Sessions ───────────────────────────────────────────────────────────────

async def save_session(session: ViewerSession) -> None:
    db = _client()
    ref = db.collection(settings.FIRESTORE_COLLECTION_SESSIONS).document(session.session_id)
    await ref.set(session.model_dump(mode="json"))
    log.debug("session_saved", session_id=session.session_id)


async def get_session(session_id: str) -> Optional[dict]:
    db = _client()
    ref = db.collection(settings.FIRESTORE_COLLECTION_SESSIONS).document(session_id)
    doc = await ref.get()
    return doc.to_dict() if doc.exists else None


# ── Alerts ─────────────────────────────────────────────────────────────────

async def save_alert(alert: BotAlert) -> None:
    db = _client()
    ref = db.collection(settings.FIRESTORE_COLLECTION_ALERTS).document(alert.alert_id)
    await ref.set(alert.model_dump(mode="json"))
    log.info("alert_saved", alert_id=alert.alert_id, severity=alert.severity)


async def get_recent_alerts(limit: int = 50) -> list[dict]:
    db = _client()
    query = (
        db.collection(settings.FIRESTORE_COLLECTION_ALERTS)
        .order_by("detected_at", direction=firestore.Query.DESCENDING)
        .limit(limit)
    )
    docs = query.stream()
    return [doc.to_dict() async for doc in docs]


# ── Merkle Audit Log ───────────────────────────────────────────────────────

async def save_merkle_root(stream_id: str, frame_index: int, root: str) -> None:
    """
    Immutable audit log: for any frame, we can prove it was in the official broadcast.
    """
    db = _client()
    ref = (
        db.collection(settings.FIRESTORE_COLLECTION_MERKLE)
        .document(stream_id)
        .collection("frames")
        .document(str(frame_index))
    )
    await ref.set({
        "stream_id": stream_id,
        "frame_index": frame_index,
        "merkle_root": root,
        "recorded_at": datetime.utcnow().isoformat(),
    })
    log.debug("merkle_root_saved", stream=stream_id, frame=frame_index)
