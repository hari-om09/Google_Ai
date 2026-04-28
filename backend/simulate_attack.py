"""
simulate_attack.py — Bot Attack Simulator
==========================================
Simulates a realistic piracy bot ring attacking the live stream.
Run this against a local or deployed instance to populate the dashboard
with real data for judges.

Usage:
    python simulate_attack.py --url http://localhost:8000 --stream demo-stream --bots 20 --legit 50

What it does:
    1. Registers N legitimate viewers (clean traffic)
    2. Registers M bot viewers as a coordinated clique
       - Same /24 subnet
       - Identical user agents
       - Suspiciously uniform request rates
    3. Keeps sending heartbeat requests every 2 seconds
    4. Watches as StreamGuard detects the clique and routes them to tarpit
"""

import asyncio
import argparse
import random
import uuid
import httpx
import json
from datetime import datetime

BOT_USER_AGENTS = [
    "streamripper/1.64.6 (linux)",
    "VLC/3.0.18 (pirate-fork)",
    "ffmpeg/6.1 rip-tool",
]

LEGIT_USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15",
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36",
]


async def register_viewer(client: httpx.AsyncClient, base_url: str, stream_id: str,
                           ip: str, ua: str, rate: float) -> str | None:
    try:
        r = await client.post(
            f"{base_url}/api/viewers/join/{stream_id}",
            params={"ip": ip, "user_agent": ua, "request_rate": rate},
            timeout=5.0,
        )
        if r.status_code == 200:
            return r.json().get("session_id")
    except Exception as e:
        print(f"  [!] Register failed: {e}")
    return None


async def viewer_heartbeat(client: httpx.AsyncClient, base_url: str,
                            session_id: str, delay: float):
    """Keep sending requests to simulate an active viewer."""
    while True:
        await asyncio.sleep(delay + random.uniform(-0.2, 0.2))
        try:
            await client.get(
                f"{base_url}/api/stream/heartbeat/{session_id}",
                timeout=3.0,
            )
        except Exception:
            pass  # silently continue


async def simulate(base_url: str, stream_id: str, num_bots: int, num_legit: int):
    print(f"""
╔══════════════════════════════════════════════════════╗
║  🔴 StreamGuard Nexus — Attack Simulator              ║
║                                                      ║
║  Target:  {base_url:<42}║
║  Stream:  {stream_id:<42}║
║  Bots:    {str(num_bots):<42}║
║  Legit:   {str(num_legit):<42}║
╚══════════════════════════════════════════════════════╝
""")

    async with httpx.AsyncClient() as client:
        tasks = []

        # ── Register legitimate viewers ──────────────────────────────────
        print(f"[+] Registering {num_legit} legitimate viewers...")
        for i in range(num_legit):
            ip  = f"10.{random.randint(0,254)}.{random.randint(0,254)}.{random.randint(1,254)}"
            ua  = random.choice(LEGIT_USER_AGENTS)
            rate = round(random.uniform(0.5, 3.0), 2)
            sid = await register_viewer(client, base_url, stream_id, ip, ua, rate)
            if sid:
                tasks.append(asyncio.create_task(
                    viewer_heartbeat(client, base_url, sid, 2.0)
                ))
                if i % 10 == 0:
                    print(f"  ... {i+1}/{num_legit} legit viewers registered")

        print(f"\n[+] Registering {num_bots} bot viewers (coordinated clique)...")
        # ── Register bot clique ──────────────────────────────────────────
        # All bots share the same /24 subnet, same UA, same request rate
        # This is exactly what the graph engine will detect
        BOT_SUBNET = f"192.168.42"
        BOT_UA     = BOT_USER_AGENTS[0]
        BOT_RATE   = 8.5   # suspiciously uniform high rate

        for i in range(num_bots):
            ip  = f"{BOT_SUBNET}.{i+1}"
            sid = await register_viewer(client, base_url, stream_id, ip, BOT_UA, BOT_RATE)
            if sid:
                tasks.append(asyncio.create_task(
                    viewer_heartbeat(client, base_url, sid, 0.5)  # aggressive polling
                ))

        print(f"✅ All viewers registered. Bot ring active.")
        print(f"\n⏳ Watch the Command Center dashboard — bot cluster should be")
        print(f"   detected and tarpitted within ~{5} seconds...")
        print(f"\n   Press Ctrl+C to stop the simulation.\n")

        # Keep everything running
        try:
            await asyncio.gather(*tasks)
        except asyncio.CancelledError:
            pass


def main():
    parser = argparse.ArgumentParser(description="StreamGuard Attack Simulator")
    parser.add_argument("--url",    default="http://localhost:8000", help="API base URL")
    parser.add_argument("--stream", default="demo-stream",           help="Stream ID")
    parser.add_argument("--bots",   type=int, default=20,            help="Number of bot viewers")
    parser.add_argument("--legit",  type=int, default=50,            help="Number of legit viewers")
    args = parser.parse_args()

    asyncio.run(simulate(args.url, args.stream, args.bots, args.legit))


if __name__ == "__main__":
    main()
