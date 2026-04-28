"""
PILLAR 1 — AI Fingerprint Engine
=================================
Generates a perceptual hash (pHash) for each video frame using imagehash.
This 'visual DNA' survives cropping, colour grading, and mild re-encoding,
letting us match stolen frames back to the official broadcast.

Also builds a Merkle tree of frame hashes so we can prove the chain of
custody for any single frame in court / DMCA submissions.
"""

from __future__ import annotations
import hashlib
import io
import struct
from datetime import datetime
from typing import Optional

import imagehash
import numpy as np
from PIL import Image

import structlog

log = structlog.get_logger(__name__)


# ── Perceptual Hashing ─────────────────────────────────────────────────────

def frame_to_phash(frame_bgr: np.ndarray, hash_size: int = 16) -> str:
    """
    Convert a raw BGR OpenCV frame → perceptual hash string.

    Uses DCT-based pHash (imagehash.phash) which is robust to:
      - JPEG re-compression
      - Minor colour shifts / filters
      - Slight cropping (up to ~10%)

    Args:
        frame_bgr: OpenCV frame in BGR format (H x W x 3 uint8)
        hash_size: Size of the hash grid. 16 → 256-bit hash.

    Returns:
        Hex string representation of the perceptual hash.
    """
    rgb = frame_bgr[:, :, ::-1]           # BGR → RGB
    pil_img = Image.fromarray(rgb)
    ph = imagehash.phash(pil_img, hash_size=hash_size)
    return str(ph)


def compare_phashes(hash_a: str, hash_b: str) -> float:
    """
    Return similarity score in [0.0, 1.0].
    1.0 = identical, 0.0 = completely different.
    """
    ih_a = imagehash.hex_to_hash(hash_a)
    ih_b = imagehash.hex_to_hash(hash_b)
    max_bits = len(ih_a.hash.flatten())
    hamming = ih_a - ih_b
    return 1.0 - (hamming / max_bits)


def is_pirated_frame(
    suspect_hash: str,
    official_hash: str,
    threshold: float = 0.92,
) -> bool:
    """
    True if the suspect frame is similar enough to the official frame
    to be considered a re-stream of the protected broadcast.
    """
    score = compare_phashes(suspect_hash, official_hash)
    log.debug("phash_compare", score=score, threshold=threshold)
    return score >= threshold


# ── Merkle Tree ────────────────────────────────────────────────────────────

def _sha256(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


class MerkleTree:
    """
    Lightweight Merkle tree over frame hashes.

    Usage:
        tree = MerkleTree()
        for frame_hash in frame_hashes:
            tree.add_leaf(frame_hash)
        root = tree.compute_root()

    The root can be stored in Firestore; any single leaf can be verified
    against the root as immutable proof of broadcast integrity.
    """

    def __init__(self):
        self._leaves: list[bytes] = []

    def add_leaf(self, frame_hash: str) -> None:
        """Add a frame's perceptual hash as a Merkle leaf."""
        self._leaves.append(_sha256(frame_hash.encode()))

    def compute_root(self) -> str:
        """Compute and return the Merkle root as a hex string."""
        if not self._leaves:
            return ""
        layer = list(self._leaves)
        while len(layer) > 1:
            if len(layer) % 2 != 0:
                layer.append(layer[-1])   # duplicate last node if odd count
            layer = [
                _sha256(layer[i] + layer[i + 1])
                for i in range(0, len(layer), 2)
            ]
        return layer[0].hex()

    def get_proof(self, index: int) -> list[dict]:
        """
        Return a Merkle proof for the leaf at `index`.
        Useful for DMCA submissions: proves a specific frame was in the
        original broadcast without revealing all other frames.
        """
        if not self._leaves:
            return []
        proof = []
        layer = list(self._leaves)
        idx = index
        while len(layer) > 1:
            if len(layer) % 2 != 0:
                layer.append(layer[-1])
            sibling_idx = idx ^ 1
            proof.append({
                "sibling": layer[sibling_idx].hex(),
                "position": "right" if idx % 2 == 0 else "left",
            })
            layer = [
                _sha256(layer[i] + layer[i + 1])
                for i in range(0, len(layer), 2)
            ]
            idx //= 2
        return proof


# ── Convenience wrapper ────────────────────────────────────────────────────

class FingerprintEngine:
    """
    Stateful engine used by the stream ingestion pipeline.
    Accumulates frame hashes and builds the Merkle tree per GOP (group of pictures).
    """

    def __init__(self, stream_id: str):
        self.stream_id = stream_id
        self.tree = MerkleTree()
        self.frame_hashes: list[str] = []

    def process_frame(self, frame_bgr: np.ndarray) -> str:
        """Hash a frame, add to Merkle tree, return the pHash string."""
        ph = frame_to_phash(frame_bgr)
        self.frame_hashes.append(ph)
        self.tree.add_leaf(ph)
        log.debug("frame_fingerprinted", stream=self.stream_id, phash=ph)
        return ph

    def get_merkle_root(self) -> str:
        return self.tree.compute_root()
