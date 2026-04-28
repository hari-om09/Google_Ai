# StreamGuard Nexus — Architecture Decisions & Week Plan

## Architecture Decisions

### Why FastAPI over Django/Flask?
- Native `async/await` support — critical for high-concurrency WebSocket streams
- Automatic OpenAPI docs generation for demo purposes
- Pydantic v2 validation with zero extra code

### Why NetworkX for the graph engine?
- Pure Python, no infrastructure dependency
- Supports full betweenness centrality, clique finding, connected components
- Visualises directly to D3-compatible JSON
- For production: swap to a graph database (Neo4j or Spanner Graph)

### Why LSB steganography over visible watermarks?
- Imperceptible to the human eye — pirates don't know they're marked
- Survives JPEG re-encoding with <5% bit error rate
- Can uniquely identify 2^256 viewers (SHA-256 hash space)

### Why tarpit over IP-ban?
- IP bans are useless against residential proxies and bot farms
- Tarpit wastes attacker resources (bandwidth, compute, time)
- Gives us forensic dwell time to gather DMCA evidence
- Attackers believe they're receiving real content

### Why Firestore over PostgreSQL?
- Native GCP integration (no VPC setup for hackathon)
- Schema-less: easy to iterate schema during the week
- Real-time listeners usable for future push notifications

---

## One-Week Execution Plan

```
DAY 1 (Mon) — Foundation
  ✓ Repo setup, Docker, .env config
  ✓ FastAPI skeleton with all routes returning 200
  ✓ Pydantic schemas locked down
  → Owner: Full team

DAY 2 (Tue) — Pillar 1: Fingerprint
  ✓ pHash engine (phash_engine.py) + unit tests
  ✓ LSB watermark inject + decode (watermark.py)
  ✓ Merkle tree audit log to Firestore
  → Owner: Python/GCP person

DAY 3 (Wed) — Pillar 2: Graph Engine
  ✓ ViewerGraph add/remove/edge logic
  ✓ Clique detection algorithm + unit tests
  ✓ Betweenness centrality + alert builder
  → Owner: Python/algorithms person

DAY 4 (Thu) — Pillar 3: Tarpit + WebSocket
  ✓ TarpitRouter + garbage segment generator
  ✓ FastAPI WebSocket push to dashboard
  ✓ GraphScanner background task wired up
  → Owner: Python/backend person

DAY 5 (Fri) — Frontend Dashboard
  ✓ D3 force graph with live WebSocket feed
  ✓ Alert feed, stats bar, tarpit monitor
  ✓ Full 3-column layout
  → Owner: React person

DAY 6 (Sat) — Integration + GCP
  ✓ Docker Compose end-to-end test
  ✓ Vertex AI Video Intelligence integration
  ✓ Cloud Run deployment
  ✓ Demo script rehearsal

DAY 7 (Sun) — Polish + Submission
  ✓ Video demo recording (2 min)
  ✓ README screenshots
  ✓ Google Solution Challenge submission form
```

---

## Demo Script (for judges)

1. **Show the dashboard** — explain the 3-column layout, live graph, stats
2. **Explain Pillar 1** — show the pHash fingerprint API, explain Merkle tree proof
3. **Show the graph forming** — point to clean vs bot nodes
4. **Trigger a bot detection** — explain the clique BFS algorithm
5. **Show tarpit in action** — explain why we don't ban (proxy rotation problem)
6. **Show Firestore** — immutable audit log, DMCA-ready proofs

---

## Testing Commands

```bash
# Run backend tests
cd backend
pytest tests/ -v

# Simulate a bot cluster joining
python utils/sim_bot_cluster.py --stream demo-stream --bots 10

# Check fingerprint API
curl -X POST http://localhost:8000/api/stream/ingest-frame/demo-stream \
     -F "frame=@test_frame.jpg"

# Check tarpit stats
curl http://localhost:8000/api/tarpit/stats
```
