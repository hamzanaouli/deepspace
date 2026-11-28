"""Verify /api/screen returns JSON that browser JSON.parse accepts."""
import json
import sys
import urllib.request

URL = "http://127.0.0.1:8765/api/screen"
BODY = json.dumps(
    {"refresh": "1", "strict": "0", "min_market_cap_b": 2, "min_score": 72}
).encode("utf-8")


def main() -> int:
    req = urllib.request.Request(
        URL,
        data=BODY,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    raw = urllib.request.urlopen(req, timeout=120).read().decode("utf-8")
    if "NaN" in raw or "Infinity" in raw:
        i = raw.find("NaN")
        if i < 0:
            i = raw.find("Infinity")
        print("FAIL: non-JSON floats in body near:", raw[max(0, i - 60) : i + 60])
        return 1
    data = json.loads(raw)
    if not data.get("ok"):
        print("FAIL: ok=false", data.get("error"))
        return 1
    n = len(data.get("stocks", []))
    print(f"OK: parsed {len(raw)} bytes, {n} stocks, matched={data.get('meta', {}).get('matched')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())