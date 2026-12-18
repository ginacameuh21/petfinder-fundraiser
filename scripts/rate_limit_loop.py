"""Rate-limit evidence — 15 rapid requests to a rate-limited endpoint.

E-02 (POST /api/pets) memiliki limit 10/menit per IP (architecture §9.1).
Expected: req 1-10 → 201, req 11-15 → 429 RATE_LIMITED.

Usage (backend harus berjalan):
    .venv\\Scripts\\python.exe scripts\\rate_limit_loop.py
"""

import os
import time

import httpx

BASE = os.environ.get("PAWFUND_BASE", "http://localhost:8000")


def main():
    client = httpx.Client(timeout=30.0)

    with open("data/uploads/milo.jpg", "rb") as f:
        photo = f.read()

    print("=== Rate limit loop: POST /api/pets (limit 10/minute) ===")
    for i in range(1, 16):
        start = time.perf_counter()
        r = client.post(
            f"{BASE}/api/pets",
            data={
                "name": f"RateTest{i}",
                "species": "cat",
                "story": "Test story for rate limit. " * 5,
                "shelter_name": "TestShelter",
            },
            files={"photo": ("t.jpg", photo, "image/jpeg")},
        )
        elapsed = (time.perf_counter() - start) * 1000
        code = ""
        if r.status_code == 429:
            try:
                code = f" {r.json()['error']['code']}"
            except Exception:
                code = ""
        print(f"Req {i:2} → {r.status_code}{code}  ({elapsed:.0f}ms)")

    client.close()


if __name__ == "__main__":
    main()
