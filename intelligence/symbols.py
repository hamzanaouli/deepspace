def tv_symbol_to_yf(ticker: str) -> str:
    s = str(ticker or "").strip()
    if ":" in s:
        s = s.split(":")[-1]
    return s.replace(".", "-")