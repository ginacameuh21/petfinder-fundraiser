"""Benchmark endpoint latencies — for writeup evidence (Operating Cost rubric).

NOTE: backend menjalankan IPBlockMiddleware (>20 req/menit → block 5 menit,
architecture §9.3). Benchmark ini menjaga tiap batch tetap <20 request per
menit dan memberi jeda agar window rate-limit bersih — supaya angka latency
yang diukur valid (bukan 429).

Usage (backend harus berjalan):
    .venv\\Scripts\\python.exe scripts\\benchmark.py
"""

import os
import time
import uuid
from statistics import median, quantiles

import httpx

BASE = os.environ.get("PAWFUND_BASE", "http://localhost:8000")

# < 20 supaya tidak memicu IP block dalam satu window 1 menit.
BATCH_N = 18
# Jeda untuk membersihkan window rate-limit/IP-block (1 menit).
WINDOW_S = 62


def benchmark_endpoint(client, method, path, n=BATCH_N, json_body=None, params=None):
    """Run n requests, measure latency (ms)."""
    latencies = []
    rate_limited = 0
    for _ in range(n):
        start = time.perf_counter()
        if method == "GET":
            r = client.get(f"{BASE}{path}", params=params)
        else:
            r = client.post(f"{BASE}{path}", json=json_body)
        latency_ms = (time.perf_counter() - start) * 1000
        if r.status_code == 429:
            rate_limited += 1
            continue
        latencies.append(latency_ms)
        assert r.status_code < 500, f"{method} {path} → {r.status_code}"

    return {
        "method": method,
        "path": path,
        "n": len(latencies),
        "rate_limited": rate_limited,
        "p50_ms": round(median(latencies), 2) if latencies else None,
        "p95_ms": (
            round(quantiles(latencies, n=20)[18], 2)
            if len(latencies) >= 20
            else (round(max(latencies), 2) if latencies else None)
        ),
        "min_ms": round(min(latencies), 2) if latencies else None,
        "max_ms": round(max(latencies), 2) if latencies else None,
    }


def _print(result):
    print(
        f"{result['method']:4} {result['path']:28} "
        f"n={result['n']:3}  p50={result['p50_ms']}ms  "
        f"p95={result['p95_ms']}ms  min={result['min_ms']}ms  "
        f"max={result['max_ms']}ms  (429={result['rate_limited']})"
    )


def main():
    client = httpx.Client(timeout=30.0)

    # Warm up (load models) + pastikan window kosong di awal.
    client.get(f"{BASE}/api/health")
    print(f"warmup OK; pausing {WINDOW_S}s untuk window bersih...")
    time.sleep(WINDOW_S)

    print("=== Health check ===")
    _print(benchmark_endpoint(client, "GET", "/api/health"))

    print(f"\n(pause {WINDOW_S}s)\n=== List pets ===")
    time.sleep(WINDOW_S)
    _print(benchmark_endpoint(client, "GET", "/api/pets", params={"limit": 10}))

    print(f"\n(pause {WINDOW_S}s)\n=== Get pet detail ===")
    time.sleep(WINDOW_S)
    pets = client.get(f"{BASE}/api/pets", params={"limit": 1}).json()
    if pets["items"]:
        pet_id = pets["items"][0]["id"]
        # -1 karena 1 request di atas (fetch id) ikut terhitung di window.
        _print(benchmark_endpoint(client, "GET", f"/api/pets/{pet_id}", n=BATCH_N - 1))

    print(f"\n(pause {WINDOW_S}s)\n=== Recommendations ===")
    time.sleep(WINDOW_S)
    donor = client.post(
        f"{BASE}/api/donors",
        json={
            "name": "BenchmarkDonor",
            "email": f"bench_{uuid.uuid4().hex[:8]}@example.com",
        },
    ).json()
    _print(
        benchmark_endpoint(
            client,
            "GET",
            "/api/recommendations",
            n=BATCH_N - 1,
            params={"donor_id": donor["id"], "top_k": 5},
        )
    )

    client.close()


if __name__ == "__main__":
    main()
