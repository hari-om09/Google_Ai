"""
tests/test_all_pillars.py
=========================
Unit tests for all three StreamGuard pillars.
Run with:  pytest tests/ -v
"""

import pytest
import numpy as np
import uuid
from datetime import datetime

# ── Pillar 1: Fingerprint ──────────────────────────────────────────────────
from core.fingerprint.phash_engine import (
    frame_to_phash, compare_phashes, is_pirated_frame,
    MerkleTree, FingerprintEngine,
)
from core.fingerprint.watermark import inject_watermark, extract_watermark_bits, identify_leaker

# ── Pillar 2: Graph ────────────────────────────────────────────────────────
from core.graph.graph_engine import (
    ViewerGraph, behaviour_vector, jaccard_behaviour_similarity, should_connect,
)

# ── Pillar 3: Tarpit ───────────────────────────────────────────────────────
from core.tarpit.tarpit_router import (
    TarpitRouter, generate_tarpit_playlist, _generate_garbage_ts_chunk,
)

from models.schemas import ViewerSession, ViewerStatus


# ── Helpers ────────────────────────────────────────────────────────────────

def make_frame(h=120, w=160, color=None) -> np.ndarray:
    """Create a test BGR frame."""
    if color:
        frame = np.zeros((h, w, 3), dtype=np.uint8)
        frame[:] = color
    else:
        frame = np.random.randint(0, 255, (h, w, 3), dtype=np.uint8)
    return frame


def make_session(ip="10.0.0.1", ua="Mozilla/5.0", rate=1.0, status=ViewerStatus.CLEAN) -> ViewerSession:
    return ViewerSession(
        session_id=str(uuid.uuid4()),
        ip_address=ip,
        user_agent=ua,
        stream_id="test-stream",
        joined_at=datetime.utcnow(),
        request_rate=rate,
        status=status,
    )


# ══════════════════════════════════════════════════════════════════════════════
# PILLAR 1 TESTS
# ══════════════════════════════════════════════════════════════════════════════

class TestPerceptualHash:

    def test_same_frame_identical_hash(self):
        frame = make_frame(color=(100, 150, 200))
        h1 = frame_to_phash(frame)
        h2 = frame_to_phash(frame)
        assert h1 == h2

    def test_similar_frames_high_similarity(self):
        frame = make_frame(color=(100, 150, 200))
        noisy = frame.copy()
        noisy[:10, :10] = [0, 0, 0]  # tiny change
        h1 = frame_to_phash(frame)
        h2 = frame_to_phash(noisy)
        assert compare_phashes(h1, h2) > 0.85

    def test_different_frames_low_similarity(self):
        f1 = make_frame(color=(10, 20, 30))
        f2 = make_frame(color=(200, 180, 160))
        h1 = frame_to_phash(f1)
        h2 = frame_to_phash(f2)
        assert compare_phashes(h1, h2) < 0.85

    def test_is_pirated_frame_detects_copy(self):
        frame = make_frame(color=(80, 100, 120))
        official = frame_to_phash(frame)
        suspect  = frame_to_phash(frame)   # identical — definite piracy
        assert is_pirated_frame(suspect, official, threshold=0.92)

    def test_is_pirated_frame_clean_original(self):
        f1 = make_frame(color=(10, 20, 30))
        f2 = make_frame(color=(200, 180, 160))
        assert not is_pirated_frame(frame_to_phash(f1), frame_to_phash(f2))


class TestMerkleTree:

    def test_empty_tree_returns_empty_root(self):
        tree = MerkleTree()
        assert tree.compute_root() == ""

    def test_single_leaf_root_is_deterministic(self):
        t1, t2 = MerkleTree(), MerkleTree()
        t1.add_leaf("abc123")
        t2.add_leaf("abc123")
        assert t1.compute_root() == t2.compute_root()

    def test_root_changes_when_leaf_changes(self):
        t1, t2 = MerkleTree(), MerkleTree()
        t1.add_leaf("frame_A")
        t2.add_leaf("frame_B")
        assert t1.compute_root() != t2.compute_root()

    def test_proof_has_correct_length(self):
        tree = MerkleTree()
        for i in range(8):
            tree.add_leaf(f"frame_{i}")
        proof = tree.get_proof(0)
        assert len(proof) == 3   # log2(8) = 3 levels


class TestFingerprintEngine:

    def test_processes_frames_and_builds_root(self):
        engine = FingerprintEngine("test-stream")
        for _ in range(4):
            engine.process_frame(make_frame())
        assert len(engine.frame_hashes) == 4
        assert engine.get_merkle_root() != ""


class TestWatermark:

    def test_watermark_survives_round_trip(self):
        frame = make_frame(h=200, w=200)
        session_id = str(uuid.uuid4())
        watermarked = inject_watermark(frame.copy(), session_id)
        bits = extract_watermark_bits(watermarked)
        assert len(bits) == 256

    def test_identify_leaker_finds_correct_session(self):
        frame = make_frame(h=200, w=200)
        sessions = [str(uuid.uuid4()) for _ in range(10)]
        leaker_idx = 3
        watermarked = inject_watermark(frame.copy(), sessions[leaker_idx])
        found = identify_leaker(watermarked, sessions)
        assert found == sessions[leaker_idx]

    def test_watermark_changes_pixels(self):
        frame = make_frame(h=200, w=200, color=(128, 128, 128))
        watermarked = inject_watermark(frame.copy(), "test-session-123")
        assert not np.array_equal(frame, watermarked)


# ══════════════════════════════════════════════════════════════════════════════
# PILLAR 2 TESTS
# ══════════════════════════════════════════════════════════════════════════════

class TestBehaviourSimilarity:

    def test_identical_sessions_max_similarity(self):
        s1 = make_session(ip="192.168.1.1", ua="bot-agent", rate=5.0)
        s2 = make_session(ip="192.168.1.2", ua="bot-agent", rate=5.0)
        score = jaccard_behaviour_similarity(s1, s2)
        assert score > 0.7

    def test_different_sessions_low_similarity(self):
        s1 = make_session(ip="10.0.0.1",  ua="Mozilla/5.0 Chrome", rate=0.5)
        s2 = make_session(ip="172.16.0.5", ua="Safari/605.1.15",    rate=9.9)
        score = jaccard_behaviour_similarity(s1, s2)
        assert score < 0.75

    def test_same_subnet_triggers_connection(self):
        s1 = make_session(ip="192.168.1.1")
        s2 = make_session(ip="192.168.1.99")
        assert should_connect(s1, s2)


class TestViewerGraph:

    def _make_bot_session(self, idx: int) -> ViewerSession:
        """Bot sessions share subnet + UA + rate."""
        return make_session(ip=f"10.13.37.{idx}", ua="streamripper/1.64.6", rate=8.5)

    def _make_legit_session(self, idx: int) -> ViewerSession:
        return make_session(
            ip=f"172.16.{idx}.{idx % 255}",
            ua=f"Mozilla/5.0 (User {idx})",
            rate=round(1.0 + idx * 0.01, 2),
        )

    def test_adds_viewers_as_nodes(self):
        g = ViewerGraph("test-stream")
        for i in range(5):
            g.add_viewer(self._make_legit_session(i))
        assert g.G.number_of_nodes() == 5

    def test_bot_clique_detected(self):
        g = ViewerGraph("test-stream")
        # Add 10 legit viewers (no clique)
        for i in range(10):
            g.add_viewer(self._make_legit_session(i + 100))
        # Add 8 bots sharing subnet + UA (should form a clique)
        for i in range(8):
            g.add_viewer(self._make_bot_session(i + 1))
        cliques = g.find_bot_cliques(min_size=5)
        assert len(cliques) > 0
        # Clique should be entirely bots from the 10.13.37.x subnet
        bot_ids = {
            sid for sid, s in g._sessions.items()
            if s.ip_address.startswith("10.13.37.")
        }
        for clique in cliques:
            for node in clique:
                assert node in bot_ids

    def test_remove_viewer(self):
        g = ViewerGraph("test-stream")
        s = self._make_legit_session(1)
        g.add_viewer(s)
        assert g.G.has_node(s.session_id)
        g.remove_viewer(s.session_id)
        assert not g.G.has_node(s.session_id)

    def test_to_dict_schema(self):
        g = ViewerGraph("test-stream")
        g.add_viewer(self._make_legit_session(1))
        d = g.to_dict()
        assert "nodes" in d and "edges" in d and "stream_id" in d

    def test_build_alert_from_clique(self):
        g = ViewerGraph("test-stream")
        for i in range(10):
            g.add_viewer(self._make_bot_session(i))
        cliques = g.find_bot_cliques(min_size=5)
        assert cliques
        alert = g.build_alert(cliques[0])
        assert alert.stream_id == "test-stream"
        assert len(alert.clique_sessions) >= 5


# ══════════════════════════════════════════════════════════════════════════════
# PILLAR 3 TESTS
# ══════════════════════════════════════════════════════════════════════════════

class TestTarpit:

    def test_enqueue_and_check(self):
        tp = TarpitRouter()
        sid = "session-bot-001"
        assert not tp.is_tarpitted(sid)
        tp.enqueue(sid)
        assert tp.is_tarpitted(sid)

    def test_idempotent_enqueue(self):
        tp = TarpitRouter()
        tp.enqueue("bot-001")
        tp.enqueue("bot-001")   # second call should not raise
        assert tp.is_tarpitted("bot-001")

    def test_record_bytes(self):
        tp = TarpitRouter()
        tp.enqueue("bot-002")
        tp.record_bytes_served("bot-002", 5000)
        stats = tp.get_stats()
        entry = next(s for s in stats if s["session_id"] == "bot-002")
        assert entry["garbage_bytes_served"] == 5000

    def test_release(self):
        tp = TarpitRouter()
        tp.enqueue("bot-003")
        tp.release("bot-003")
        assert not tp.is_tarpitted("bot-003")

    def test_garbage_ts_chunk_starts_with_sync(self):
        chunk = _generate_garbage_ts_chunk(188 * 10)
        # Every MPEG-TS packet must start with sync byte 0x47
        for i in range(10):
            assert chunk[i * 188] == 0x47

    def test_playlist_is_valid_hls(self):
        playlist = generate_tarpit_playlist(num_segments=10)
        assert "#EXTM3U" in playlist
        assert "#EXTINF" in playlist
        assert ".ts" in playlist
