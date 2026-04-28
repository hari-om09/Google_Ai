"""viewers.py — Viewer session management routes"""
from fastapi import APIRouter
import uuid
from datetime import datetime
from models.schemas import ViewerSession, ViewerStatus
import structlog

log = structlog.get_logger(__name__)
router = APIRouter()

# Re-use graph store from stream.py via import
from api.routes.stream import _get_graph, _tarpit

@router.post("/join/{stream_id}")
async def viewer_join(stream_id: str, ip: str, user_agent: str, request_rate: float = 1.0):
    """Register a new viewer and add to the graph."""
    session = ViewerSession(
        session_id=str(uuid.uuid4()),
        ip_address=ip,
        user_agent=user_agent,
        stream_id=stream_id,
        joined_at=datetime.utcnow(),
        request_rate=request_rate,
    )
    graph = _get_graph(stream_id)
    graph.add_viewer(session)
    log.info("viewer_joined", session=session.session_id, stream=stream_id)
    return {"session_id": session.session_id, "watermark_id": str(uuid.uuid4())}


@router.delete("/leave/{stream_id}/{session_id}")
async def viewer_leave(stream_id: str, session_id: str):
    """Remove a viewer who disconnected."""
    graph = _get_graph(stream_id)
    graph.remove_viewer(session_id)
    return {"status": "removed"}


@router.get("/list/{stream_id}")
async def list_viewers(stream_id: str):
    """Return all nodes in the graph for the dashboard."""
    graph = _get_graph(stream_id)
    return graph.to_dict()
