"""
Centralised settings loaded from environment / .env file.
All modules import from here — never read os.environ directly.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # GCP
    GCP_PROJECT_ID: str = "streamguard-dev"
    GCP_REGION: str = "us-central1"
    GOOGLE_APPLICATION_CREDENTIALS: str = "./gcp-key.json"

    # Firestore collections
    FIRESTORE_COLLECTION_SESSIONS: str = "viewer_sessions"
    FIRESTORE_COLLECTION_ALERTS: str = "bot_alerts"
    FIRESTORE_COLLECTION_MERKLE: str = "merkle_logs"

    # Pub/Sub
    PUBSUB_TOPIC_FRAMES: str = "stream-frames"
    PUBSUB_TOPIC_ALERTS: str = "bot-detections"

    # App behaviour
    SECRET_KEY: str = "dev-secret"
    STREAM_CHUNK_DURATION_SECS: int = 2
    TARPIT_GARBAGE_SEGMENTS: int = 999
    GRAPH_SCAN_INTERVAL_SECS: int = 5
    BOT_CLIQUE_THRESHOLD: int = 5          # min clique size to flag
    SIMILARITY_THRESHOLD: float = 0.92     # perceptual hash similarity


settings = Settings()
