"""
Pydantic schemas shared across all pillars.
"""

from __future__ import annotations
from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


# ── Enums ──────────────────────────────────────────────────────────────────

class ViewerStatus(str, Enum):
    CLEAN   = "clean"
    SUSPECT = "suspect"
    BOT     = "bot"
    TARPIT  = "tarpit"


class AlertSeverity(str, Enum):
    LOW      = "low"
    MEDIUM   = "medium"
    HIGH     = "high"
    CRITICAL = "critical"


# ── Viewer Session ─────────────────────────────────────────────────────────

class ViewerSession(BaseModel):
    session_id: str
    ip_address: str
    user_agent: str
    stream_id: str
    joined_at: datetime = Field(default_factory=datetime.utcnow)
    last_seen: datetime = Field(default_factory=datetime.utcnow)
    status: ViewerStatus = ViewerStatus.CLEAN
    request_rate: float = 0.0          # requests per second
    watermark_id: Optional[str] = None # injected watermark token


# ── Stream Frame ───────────────────────────────────────────────────────────

class StreamFrame(BaseModel):
    stream_id: str
    frame_index: int
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    perceptual_hash: Optional[str] = None
    merkle_hash: Optional[str] = None


# ── Bot Alert ──────────────────────────────────────────────────────────────

class BotAlert(BaseModel):
    alert_id: str
    stream_id: str
    severity: AlertSeverity
    clique_sessions: list[str]         # session IDs in the detected bot clique
    detected_at: datetime = Field(default_factory=datetime.utcnow)
    graph_centrality: float = 0.0      # highest betweenness centrality in clique
    action_taken: str = "tarpit"


# ── Tarpit Status ──────────────────────────────────────────────────────────

class TarpitEntry(BaseModel):
    session_id: str
    entered_at: datetime = Field(default_factory=datetime.utcnow)
    garbage_bytes_served: int = 0
    still_active: bool = True


# ── WebSocket push event (sent to dashboard) ───────────────────────────────

class WSEvent(BaseModel):
    event_type: str                    # "alert" | "graph_update" | "tarpit_update"
    payload: dict
    timestamp: datetime = Field(default_factory=datetime.utcnow)
