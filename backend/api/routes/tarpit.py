"""tarpit.py — Tarpit delivery endpoints"""
from fastapi import APIRouter
from fastapi.responses import PlainTextResponse, StreamingResponse
from api.routes.stream import _tarpit
from core.tarpit.tarpit_router import generate_tarpit_playlist, stream_garbage_segment

router = APIRouter()

@router.get("/playlist/{session_id}.m3u8", response_class=PlainTextResponse)
async def tarpit_playlist(session_id: str):
    """Serve a garbage HLS playlist to a bot."""
    return generate_tarpit_playlist()

@router.get("/segment/{segment_id}.ts")
async def tarpit_segment(segment_id: int, session_id: str = "unknown"):
    """Serve a garbage MPEG-TS segment, slowly."""
    return StreamingResponse(
        stream_garbage_segment(session_id, _tarpit),
        media_type="video/mp2t",
    )

@router.get("/stats")
async def tarpit_stats():
    """Dashboard stats: how many bots are in the tarpit."""
    return {"tarpitted_sessions": _tarpit.get_stats()}
