"""
sim_bot_cluster.py — Demo utility
===================================
Simulates a coordinated bot ring joining a stream.
Use this during the hackathon demo to show the graph engine detect
and tarpit a bot cluster in real time.

Usage:
    python utils/sim_bot_cluster.py --stream demo-stream --bots 12 --legit 30
"""

import argparse
import asyncio
import random
import uuid
import httpx

BASE_URL = "http://localhost:8000"

BOT_USER_AGENTS = [
    "python-requests/2.31.0",
    "Go-http-client/1.1",
    "curl/7.88.1",
    "libwww-perl/6.67",
]

LEGIT_USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)",
]


async def join_viewer(client, stream_id, ip, user_agent, rate, label="viewer"):
    resp = await client.post(f"{BASE_URL}/api/viewers/join/{stream_id}", params={
        "ip": ip, "user_agent": user_agent, "request_rate": rate,
    })
    if resp.status_code == 200:
        sid = resp.json()["session_id"]
        print(f"  [{label}] joined  ip={ip}  rate={rate:.1f}  sid={sid[-8:]}")
        return sid
    else:
        print(f"  [ERROR] {resp.status_code} {resp.text}")
        return None


async def main(stream_id, num_bots, num_legit):
    print(f"\n🛡️  StreamGuard Nexus — Bot Cluster Simulator")
    print(f"   Stream  : {stream_id}")
    print(f"   Bots    : {num_bots}")
    print(f"   Legit   : {num_legit}\n")

    async with httpx.AsyncClient(timeout=10) as client:

        # ── Legitimate viewers (varied IPs, UAs, rates) ──────────────────
        print("📡 Simulating legitimate viewers...")
        for i in range(num_legit):
            ip = f"{random.randint(10,200)}.{random.randint(0,255)}.{random.randint(0,255)}.{random.randint(1,254)}"
            ua = random.choice(LEGIT_USER_AGENTS)
            rate = random.uniform(0.5, 3.0)
            await join_viewer(client, stream_id, ip, ua, rate, label="legit")
            await asyncio.sleep(0.05)

        # ── Bot cluster (same subnet, identical UA, identical rate) ───────
        print(f"\n🤖 Simulating bot cluster ({num_bots} bots from same farm)...")
        bot_subnet = f"192.168.{random.randint(1,10)}"
        bot_ua = random.choice(BOT_USER_AGENTS)
        bot_rate = 8.5  # identical request rate — key clique signal

        for i in range(num_bots):
            ip = f"{bot_subnet}.{i + 1}"
            await join_viewer(client, stream_id, ip, bot_ua, bot_rate, label="BOT")
            await asyncio.sleep(0.02)

        print(f"\n⏳ Waiting for graph scanner to detect the cluster...")
        print(f"   (Scanner runs every 5 seconds by default)")
        print(f"\n✅ Done. Watch the dashboard for red nodes and alerts!")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--stream", default="demo-stream")
    parser.add_argument("--bots",  type=int, default=10)
    parser.add_argument("--legit", type=int, default=25)
    args = parser.parse_args()
    asyncio.run(main(args.stream, args.bots, args.legit))
