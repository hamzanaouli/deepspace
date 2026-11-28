_SYMBOL_ALIASES = {
    "TSMC": "TSM",
    "GOOGLE": "GOOGL",
    "FACEBOOK": "META",
    "FB": "META",
    "BERKSHIRE": "BRK.B",
    "BRK": "BRK.B",
    "AMAZON": "AMZN",
    "MICROSOFT": "MSFT",
    "APPLE": "AAPL",
    "NVIDIA": "NVDA",
}


def resolve_user_symbol(symbol: str) -> str:
    s = str(symbol or "").strip().upper()
    if ":" in s:
        s = s.split(":", 1)[-1]
    return _SYMBOL_ALIASES.get(s, s)


def tv_symbol_to_yf(ticker: str) -> str:
    s = str(ticker or "").strip()
    if ":" in s:
        s = s.split(":")[-1]
    return s.replace(".", "-")