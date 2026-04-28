"""
FastAPI route: /api/stream
Handles stream frame ingestion and the WebSocket connection for the dashboard.
"""

from __future__ import annotations
import asyncio
import json
import uuid
from datetime import datetime

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, UploadFile, File
from fastapi.responses import StreamingResponse
import numpy as np
import cv2
import structlog

from core.fingerprint.phash_engine import FingerprintEngine
from core.fingerprint.watermark import inject_watermark
from core.graph.graph_engine import ViewerGraph
from core.graph.scanner import GraphScanner
from core.tarpit.tarpit_router import TarpitRouter, generate_tarpit_playlist, stream_garbage_segment
from models.schemas import ViewerSession, WSEvent, BotAlert
from utils.config import settings

log = structlog.get_logger(__name__)
router = APIRouter()

# ── Shared singletons (in-memory for MVP) ─────────────────────────────────
_graphs: dict[str, ViewerGraph] = {}
_tarpit = TarpitRouter()
_fingerprints: dict[str, FingerprintEngine] = {}
_ws_clients: list[WebSocket] = []


def _get_graph(stream_id: str) -> ViewerGraph:
    if stream_id not in _graphs:
        _graphs[stream_id] = ViewerGraph(stream_id)
    return _graphs[stream_id]


def _get_fingerprint(stream_id: str) -> FingerprintEngine:
    if stream_id not in _fingerprints:
        _fingerprints[stream_id] = FingerprintEngine(stream_id)
    return _fingerprints[stream_id]


async def _broadcast_ws(event: WSEvent) -> None:
    """Push a WSEvent to all connected dashboard clients."""
    payload = event.model_dump_json()
    dead = []
    for ws in _ws_clients:
        try:
            await ws.send_text(payload)
        except Exception:
            dead.append(ws)
    for ws in dead:
        _ws_clients.remove(ws)


async def _on_bot_alert(alert: BotAlert) -> None:
    event = WSEvent(event_type="alert", payload=alert.model_dump())
    await _broadcast_ws(event)


# ── WebSocket: Dashboard live feed ────────────────────────────────────────

@router.websocket("/ws/{stream_id}")
async def stream_websocket(websocket: WebSocket, stream_id: str):
    """
    Dashboard connects here. We push:
      - graph_update every 3s (nodes + edges JSON)
      - alert events when bots are detected
    """
    await websocket.accept()
    _ws_clients.append(websocket)
    log.info("dashboard_connected", stream=stream_id)

    graph = _get_graph(stream_id)
    scanner = GraphScanner(graph, _tarpit, on_alert=_on_bot_alert)
    scan_task = asyncio.create_task(scanner.run())

    try:
        while True:
            # Push graph snapshot every 3 seconds
            await asyncio.sleep(3)
            event = WSEvent(event_type="graph_update", payload=graph.to_dict())
            await websocket.send_text(event.model_dump_json())
    except WebSocketDisconnect:
        log.info("dashboard_disconnected", stream=stream_id)
    finally:
        scanner.stop()
        scan_task.cancel()
        if websocket in _ws_clients:
            _ws_clients.remove(websocket)


# ── POST /ingest-frame: fingerprint a raw frame ───────────────────────────

@router.post("/ingest-frame/{stream_id}")
async def ingest_frame(stream_id: str, frame: UploadFile = File(...)):
    """
    Receive a raw JPEG frame from the encoder pipeline.
    Compute pHash, add to Merkle tree, return fingerprint data.
    """
    raw = await frame.read()
    arr = np.frombuffer(raw, np.uint8)
    bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)

    if bgr is None:
        return {"error": "invalid_image"}

    engine = _get_fingerprint(stream_id)
    phash = engine.process_frame(bgr)
    root = engine.get_merkle_root()

    return {
        "stream_id": stream_id,
        "phash": phash,
        "merkle_root": root,
        "frame_count": len(engine.frame_hashes),
    }
