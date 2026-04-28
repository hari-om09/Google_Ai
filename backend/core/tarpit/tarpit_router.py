"""
PILLAR 3 — Algorithmic Tarpit
==============================
When a bot cluster is detected, we don't ban them — they'd just rotate proxies.
Instead, we transparently redirect their requests to the Tarpit.

The Tarpit serves an INFINITE LOOP of garbage HLS segments:
  - Valid enough HLS headers to fool the bot's player into thinking it's real
  - Garbage MPEG-TS data that plays as static / black frames
  - Slow drip delivery to waste the bot server's bandwidth and resources
  - Chunk sizes that match real stream chunks (to avoid detection)

This approach:
  1. Wastes the pirate's bandwidth instead of ours
  2. Keeps them confused for hours — they don't know they're caught
  3. Gives us time to gather forensic data for DMCA takedowns

Real-world equivalent: Spotify's 'musicbot honeypot', Cloudflare's 'Tarpit'
"""

from __future__ import annotations
import asyncio
import os
import random
import struct
import time
import uuid
from collections import defaultdict
from datetime import datetime
from typing import AsyncIterator

import structlog

from utils.config import settings

log = structlog.get_logger(__name__)


# ── Garbage Segment Generator ──────────────────────────────────────────────

def _generate_garbage_ts_chunk(size_bytes: int = 188 * 50) -> bytes:
    """
    Generate a syntactically plausible but content-garbage MPEG-TS chunk.
    MPEG-TS packets are exactly 188 bytes each, starting with 0x47 (sync byte).
    We write valid sync bytes and scramble the rest.
    """
    packets = []
    num_packets = size_bytes // 188
    for _ in range(num_packets):
        sync = b'\x47'                          # MPEG-TS sync byte
        garbage = os.urandom(187)               # pure entropy payload
        packets.append(sync + garbage)
    return b"".join(packets)


GARBAGE_HLS_PLAYLIST = """#EXTM3U
#EXT-X-VERSION:3
#EXT-X-TARGETDURATION:2
#EXT-X-MEDIA-SEQUENCE:0
"""


def garbage_segment_url(segment_index: int) -> str:
    return f"/api/tarpit/segment/{segment_index}.ts"


def generate_tarpit_playlist(num_segments: int = 999) -> str:
    """
    Generate an HLS playlist that loops through garbage segments forever.
    The bot's player will keep requesting and playing garbage.
    """
    lines = [GARBAGE_HLS_PLAYLIST]
    for i in range(num_segments):
        lines.append(f"#EXTINF:2.0,")
        lines.append(garbage_segment_url(i % 200))   # cycle through 200 garbage segs
    return "\n".join(lines)


# ── Tarpit Router ──────────────────────────────────────────────────────────

class TarpitRouter:
    """
    Maintains the set of tarpitted session IDs.
    FastAPI middleware checks this before serving real stream chunks.
    """

    def __init__(self):
        self._tarpitted: dict[str, dict] = {}   # session_id → metadata
        self._stats: dict[str, int] = defaultdict(int)   # session_id → bytes served

    def enqueue(self, session_id: str) -> None:
        """Send a session to the tarpit."""
        if session_id not in self._tarpitted:
            self._tarpitted[session_id] = {
                "entered_at": datetime.utcnow().isoformat(),
                "garbage_bytes_served": 0,
            }
            log.warning("session_tarpitted", session_id=session_id)

    def is_tarpitted(self, session_id: str) -> bool:
        return session_id in self._tarpitted

    def record_bytes_served(self, session_id: str, num_bytes: int) -> None:
        if session_id in self._tarpitted:
            self._tarpitted[session_id]["garbage_bytes_served"] += num_bytes

    def get_stats(self) -> list[dict]:
        return [
            {"session_id": sid, **meta}
            for sid, meta in self._tarpitted.items()
        ]

    def release(self, session_id: str) -> None:
        """Remove from tarpit (e.g. if we decide to escalate to hard-block)."""
        self._tarpitted.pop(session_id, None)


# ── Streaming garbage delivery ─────────────────────────────────────────────

async def stream_garbage_segment(
    session_id: str,
    tarpit: TarpitRouter,
    chunk_size: int = 188 * 50,
    delay_secs: float = 0.1,
) -> AsyncIterator[bytes]:
    """
    Async generator that dribbles garbage TS data to the bot.
    We intentionally slow it down to `delay_secs` per chunk to
    maximize resource consumption on the pirate's side.
    """
    total_sent = 0
    for _ in range(settings.TARPIT_GARBAGE_SEGMENTS):
        chunk = _generate_garbage_ts_chunk(chunk_size)
        tarpit.record_bytes_served(session_id, len(chunk))
        total_sent += len(chunk)
        yield chunk
        await asyncio.sleep(delay_secs)   # slow drip

    log.info(
        "tarpit_session_exhausted",
        session_id=session_id,
        total_mb=round(total_sent / 1_048_576, 2),
    )
