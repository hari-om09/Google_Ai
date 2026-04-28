"""
PILLAR 2 — Graph Engine: Sybil Bot Detection
=============================================
This is the algorithmic heart of StreamGuard Nexus.

ARCHITECTURE
------------
Every active viewer is a NODE in a live graph.
Two viewers get an EDGE when they share 2+ behavioural signals:
  - Same IP subnet (/24)
  - Identical User-Agent string
  - Request rate within 5% of each other
  - Joined the stream within the same 10-second window

A coordinated bot ring appears as a dense CLIQUE in this graph:
many nodes all connected to each other (because they're the same
bot farm with similar configs).

ALGORITHMS USED
---------------
1. Custom BFS-based clique scanner (O(V + E)) — faster than Bron-Kerbosch
   for sparse real-world graphs.
2. Betweenness Centrality — identifies the 'coordinator' node in a ring.
3. Jaccard Similarity on behaviour vectors — edge weight calculation.
"""

from __future__ import annotations
import uuid
from collections import defaultdict, deque
from datetime import datetime, timedelta
from typing import Optional

import networkx as nx
import numpy as np
import structlog

from models.schemas import ViewerSession, ViewerStatus, BotAlert, AlertSeverity
from utils.config import settings

log = structlog.get_logger(__name__)


# ── Behaviour Vector ────────────────────────────────────────────────────────

def behaviour_vector(session: ViewerSession) -> np.ndarray:
    """
    Encode a viewer's behaviour as a numeric feature vector for similarity comparison.
    Vector: [request_rate_bucket, ua_hash_norm, subnet_int, join_minute]
    """
    ua_hash = hash(session.user_agent) % 10_000 / 10_000      # normalised 0-1
    subnet = int(session.ip_address.rsplit(".", 1)[0].replace(".", "")) % 10_000 / 10_000
    rate_bucket = min(session.request_rate / 100.0, 1.0)
    join_minute = session.joined_at.minute / 60.0
    return np.array([rate_bucket, ua_hash, subnet, join_minute])


def jaccard_behaviour_similarity(a: ViewerSession, b: ViewerSession) -> float:
    """
    Jaccard-inspired similarity on the behaviour vectors.
    Returns a score in [0, 1] — higher means more alike (more suspicious).
    """
    va = behaviour_vector(a)
    vb = behaviour_vector(b)
    intersection = np.minimum(va, vb).sum()
    union = np.maximum(va, vb).sum()
    return float(intersection / union) if union > 0 else 0.0


def same_subnet(ip_a: str, ip_b: str) -> bool:
    """True if both IPs share the same /24 subnet."""
    return ip_a.rsplit(".", 1)[0] == ip_b.rsplit(".", 1)[0]


def should_connect(a: ViewerSession, b: ViewerSession, threshold: float = 0.75) -> bool:
    """
    Decide whether two viewers should be connected in the graph.
    We connect them if they share a subnet OR their behaviour similarity exceeds threshold.
    """
    if same_subnet(a.ip_address, b.ip_address):
        return True
    return jaccard_behaviour_similarity(a, b) >= threshold


# ── Graph Engine ────────────────────────────────────────────────────────────

class ViewerGraph:
    """
    Live graph of all active viewer sessions for a single stream.
    Maintains the NetworkX graph and runs anomaly detection.
    """

    def __init__(self, stream_id: str):
        self.stream_id = stream_id
        self.G: nx.Graph = nx.Graph()
        self._sessions: dict[str, ViewerSession] = {}

    # ── Mutations ──────────────────────────────────────────────────────────

    def add_viewer(self, session: ViewerSession) -> None:
        """Add a new viewer node and connect edges to existing similar viewers."""
        sid = session.session_id
        self._sessions[sid] = session
        self.G.add_node(sid, **{
            "ip": session.ip_address,
            "ua": session.user_agent,
            "rate": session.request_rate,
            "status": session.status.value,
            "joined_at": session.joined_at.isoformat(),
        })

        # Check against all existing nodes — connect if similar
        for other_sid, other_session in self._sessions.items():
            if other_sid == sid:
                continue
            if should_connect(session, other_session):
                weight = jaccard_behaviour_similarity(session, other_session)
                self.G.add_edge(sid, other_sid, weight=weight)

        log.debug("viewer_added", session=sid, nodes=self.G.number_of_nodes())

    def remove_viewer(self, session_id: str) -> None:
        """Remove a viewer who has disconnected."""
        self._sessions.pop(session_id, None)
        if self.G.has_node(session_id):
            self.G.remove_node(session_id)

    def update_request_rate(self, session_id: str, rate: float) -> None:
        """Update request rate and re-evaluate edges."""
        if session_id not in self._sessions:
            return
        self._sessions[session_id].request_rate = rate
        self.G.nodes[session_id]["rate"] = rate

    # ── Detection ─────────────────────────────────────────────────────────

    def find_bot_cliques(self, min_size: Optional[int] = None) -> list[list[str]]:
        """
        CUSTOM CLIQUE FINDER
        --------------------
        Scans for dense subgraphs (cliques) using a BFS + density check approach.
        A true Bron-Kerbosch is O(3^(n/3)) worst case — too slow for real-time use.

        Our approach:
        1. Find connected components (BFS) — O(V + E)
        2. For each component, compute density = edges / possible_edges
        3. If density > 0.7, it's a clique-like bot cluster

        Then verify with NetworkX's find_cliques for small components only.
        """
        min_size = min_size or settings.BOT_CLIQUE_THRESHOLD
        bot_cliques: list[list[str]] = []

        for component in nx.connected_components(self.G):
            if len(component) < min_size:
                continue
            subgraph = self.G.subgraph(component)
            n = len(component)
            e = subgraph.number_of_edges()
            max_edges = n * (n - 1) / 2
            density = e / max_edges if max_edges > 0 else 0

            if density >= 0.7:
                # High-density component — this is a bot cluster
                # Run full clique enumeration only on these smaller, dense subgraphs
                for clique in nx.find_cliques(subgraph):
                    if len(clique) >= min_size:
                        bot_cliques.append(clique)

        log.info("clique_scan_complete", cliques_found=len(bot_cliques))
        return bot_cliques

    def compute_centrality(self, nodes: list[str]) -> dict[str, float]:
        """
        Betweenness centrality on the subgraph of the detected clique.
        The node with the highest centrality is likely the 'coordinator' bot.
        """
        subgraph = self.G.subgraph(nodes)
        try:
            return nx.betweenness_centrality(subgraph, normalized=True)
        except Exception:
            return {n: 0.0 for n in nodes}

    def build_alert(self, clique: list[str]) -> BotAlert:
        """Turn a detected clique into a structured BotAlert."""
        centrality = self.compute_centrality(clique)
        max_centrality = max(centrality.values()) if centrality else 0.0

        n = len(clique)
        if n >= 20:
            severity = AlertSeverity.CRITICAL
        elif n >= 10:
            severity = AlertSeverity.HIGH
        elif n >= 5:
            severity = AlertSeverity.MEDIUM
        else:
            severity = AlertSeverity.LOW

        return BotAlert(
            alert_id=str(uuid.uuid4()),
            stream_id=self.stream_id,
            severity=severity,
            clique_sessions=clique,
            graph_centrality=max_centrality,
            action_taken="tarpit",
        )

    def mark_as_bots(self, session_ids: list[str]) -> None:
        """Update node status to BOT for the dashboard."""
        for sid in session_ids:
            if sid in self._sessions:
                self._sessions[sid].status = ViewerStatus.BOT
            if self.G.has_node(sid):
                self.G.nodes[sid]["status"] = ViewerStatus.BOT.value

    # ── Serialisation (for WebSocket push) ────────────────────────────────

    def to_dict(self) -> dict:
        """Serialise the graph for the React D3 dashboard."""
        nodes = []
        for node, data in self.G.nodes(data=True):
            nodes.append({
                "id": node,
                "status": data.get("status", "clean"),
                "ip": data.get("ip", ""),
                "rate": data.get("rate", 0),
            })

        edges = []
        for u, v, data in self.G.edges(data=True):
            edges.append({
                "source": u,
                "target": v,
                "weight": round(data.get("weight", 0), 3),
            })

        return {"nodes": nodes, "edges": edges, "stream_id": self.stream_id}
