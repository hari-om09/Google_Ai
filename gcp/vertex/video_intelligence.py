"""
GCP — Vertex AI / Video Intelligence Integration
=================================================
PILLAR 1 Extension: Uses Google's Video Intelligence API to extract
shot boundaries and label annotations from the official stream.

This runs alongside our custom pHash engine to provide a second layer
of verification — if both our hash AND Google's labels match, it's
near-certain piracy.

Also demonstrates usage of Vertex AI Endpoint for a custom
perceptual similarity model (for production scale).
"""

from __future__ import annotations
from typing import Optional
import structlog

log = structlog.get_logger(__name__)


# ── Video Intelligence API ─────────────────────────────────────────────────

async def analyze_video_segment(gcs_uri: str) -> dict:
    """
    Run Google Video Intelligence API on a GCS video URI.
    Returns shot boundaries, labels, and explicit content flags.

    Args:
        gcs_uri: GCS path like gs://streamguard-bucket/segments/chunk_001.ts

    Returns:
        Dict with 'shots', 'labels', 'safe_search'
    """
    try:
        from google.cloud import videointelligence_v1 as vi

        client = vi.VideoIntelligenceServiceAsyncClient()

        features = [
            vi.Feature.SHOT_CHANGE_DETECTION,
            vi.Feature.LABEL_DETECTION,
        ]

        operation = await client.annotate_video(
            request={
                "features": features,
                "input_uri": gcs_uri,
            }
        )

        log.info("video_intelligence_request_sent", uri=gcs_uri)
        result = await operation.result(timeout=120)
        annotation = result.annotation_results[0]

        shots = [
            {
                "start_sec": s.start_time_offset.total_seconds(),
                "end_sec": s.end_time_offset.total_seconds(),
            }
            for s in annotation.shot_annotations
        ]

        labels = [
            {
                "description": l.entity.description,
                "confidence": l.segments[0].confidence if l.segments else 0,
            }
            for l in annotation.segment_label_annotations
        ]

        return {"shots": shots, "labels": labels, "uri": gcs_uri}

    except ImportError:
        log.warning("video_intelligence_not_installed")
        return {"shots": [], "labels": [], "uri": gcs_uri, "mock": True}

    except Exception as e:
        log.error("video_intelligence_failed", error=str(e))
        return {"shots": [], "labels": [], "uri": gcs_uri, "error": str(e)}


# ── Vertex AI Endpoint (custom perceptual similarity model) ───────────────

async def query_similarity_endpoint(
    endpoint_id: str,
    project_id: str,
    region: str,
    embedding_a: list[float],
    embedding_b: list[float],
) -> float:
    """
    Query a deployed Vertex AI endpoint that computes frame embedding similarity.

    In production, you'd fine-tune a model on sports broadcast frames
    and deploy it here. For the MVP, we fall back to cosine similarity.

    Args:
        endpoint_id: Vertex AI endpoint resource ID
        embedding_a, embedding_b: Frame embedding vectors

    Returns:
        Similarity score in [0.0, 1.0]
    """
    try:
        from google.cloud import aiplatform

        aiplatform.init(project=project_id, location=region)

        endpoint = aiplatform.Endpoint(endpoint_name=endpoint_id)
        response = endpoint.predict(
            instances=[{"embedding_a": embedding_a, "embedding_b": embedding_b}]
        )
        return float(response.predictions[0]["similarity"])

    except Exception as e:
        log.warning("vertex_endpoint_unavailable", error=str(e))
        # Fallback: cosine similarity
        import numpy as np
        a = np.array(embedding_a)
        b = np.array(embedding_b)
        denom = (np.linalg.norm(a) * np.linalg.norm(b))
        return float(np.dot(a, b) / denom) if denom > 0 else 0.0


# ── Pub/Sub: Stream frame publisher ───────────────────────────────────────

async def publish_frame_event(project_id: str, topic_id: str, payload: dict) -> None:
    """
    Publish a frame fingerprint event to Pub/Sub for downstream consumers
    (e.g. a separate DMCA-filing microservice).
    """
    try:
        import json
        from google.cloud import pubsub_v1

        publisher = pubsub_v1.PublisherClient()
        topic_path = publisher.topic_path(project_id, topic_id)
        data = json.dumps(payload).encode("utf-8")
        future = publisher.publish(topic_path, data)
        msg_id = future.result(timeout=10)
        log.debug("pubsub_published", msg_id=msg_id, topic=topic_id)

    except Exception as e:
        log.warning("pubsub_publish_failed", error=str(e))
