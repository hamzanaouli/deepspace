#!/usr/bin/env python3
from buy_signal import buy_potential


def main() -> int:
    bp = buy_potential(85, 80, 82, [])
    assert bp["signal"] == "STRONG_BUY"
    bp2 = buy_potential(40, 40, 45, ["Heavy debt"])
    assert bp2["signal"] == "AVOID"
    print("OK: buy_potential")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())