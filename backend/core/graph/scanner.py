"""
PILLAR 2 — Graph Scanner Background Task
=========================================
Runs periodically (every GRAPH_SCAN_INTERVAL_SECS) to scan the viewer graph,
detect bot cliques, trigger tarpit routing, and push alerts to the dashboard.
"""

from __future__ import annotations
import asyncio
from typing import Callable, Awaitable

import structlog

from core.graph.graph_engine import ViewerGraph
from core.tarpit.tarpit_router import TarpitRouter
from models.schemas import BotAlert
from utils.config import settings

log = structlog.get_logger(__name__)


class GraphScanner:
    """
    Background coroutine that continuously monitors the viewer graph.

    Usage:
        scanner = GraphScanner(graph, tarpit, on_alert=push_to_websocket)
        asyncio.create_task(scanner.run())
    """

    def __init__(
        self,
        graph: ViewerGraph,
        tarpit: TarpitRouter,
        on_alert: Callable[[BotAlert], Awaitable[None]],
    ):
        self.graph = graph
        self.tarpit = tarpit
        self.on_alert = on_alert
        self._running = False

    async def run(self) -> None:
        """Main scan loop. Stops when _running is set to False."""
        self._running = True
        log.info("graph_scanner_started", interval=settings.GRAPH_SCAN_INTERVAL_SECS)

        while self._running:
            await asyncio.sleep(settings.GRAPH_SCAN_INTERVAL_SECS)
            await self._scan_once()

    async def _scan_once(self) -> None:
        cliques = self.graph.find_bot_cliques()

        for clique in cliques:
            alert = self.graph.build_alert(clique)
            log.warning(
                "bot_cluster_detected",
                clique_size=len(clique),
                severity=alert.severity,
                alert_id=alert.alert_id,
            )

            # Mark nodes as bots in the graph (affects dashboard colouring)
            self.graph.mark_as_bots(clique)

            # Route bot sessions to the tarpit
            for session_id in clique:
                self.tarpit.enqueue(session_id)

            # Push alert to dashboard via WebSocket callback
            await self.on_alert(alert)

    def stop(self) -> None:
        self._running = False
        log.info("graph_scanner_stopped")
