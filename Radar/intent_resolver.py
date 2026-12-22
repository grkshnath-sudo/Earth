import re

STOP_WORDS = {
    "news", "khabar", "khabre", "latest", "aaj", "ki", "ka", "ke", "ko",
    "se", "me", "mein", "aur", "batao", "dikhao", "update", "updates",
    "live", "today", "about", "ke bare mein", "bare", "par"
}

ALIASES = {
    "modi": "Narendra Modi",
    "pm modi": "Narendra Modi",
    "narendra": "Narendra Modi",
    "nagar": "Ahilyanagar",
    "ahmednagar": "Ahilyanagar",
    "vikhe": "Radhakrishna Vikhe Patil",
    "lanke": "Nilesh Dnyandev Lanke",
    "wakchaure": "Bhausaheb Rajaram Wakchaure",
    "jagtap": "Sangram Jagtap",
    "pawar": "Rohit Pawar",
    "rajale": "Monica Rajale",
    "date": "Kashinath Date",
    "pachpute": "Babanrao Pachpute",
    "kardile": "Akshay Shivajirao Kardile",
}

def resolve_intent(text: str, watchlist: list[str]) -> dict:
    raw = (text or "").strip()
    low = re.sub(r"[^\w\s]", " ", raw.lower())
    tokens = [t for t in low.split() if t and t not in STOP_WORDS]
    cleaned = " ".join(tokens).strip()

    is_rashifal = any(k in low for k in ("rashifal", "rashi", "kundli", "horoscope"))
    is_status = any(k in low for k in ("status", "brhmaa", "bhairav", "background", "sach"))

    for alias, canon in ALIASES.items():
        if re.search(rf"\b{re.escape(alias)}\b", low):
            return {"kind": "topic", "query": canon, "matched_watchlist": True, "is_rashifal": is_rashifal}

    for item in watchlist:
        il = item.lower()
        if il in low or (cleaned and cleaned in il):
            return {"kind": "topic", "query": item, "matched_watchlist": True, "is_rashifal": is_rashifal}

    if is_status:
        return {"kind": "status", "query": raw, "matched_watchlist": True, "is_rashifal": False}
    if is_rashifal:
        return {"kind": "rashifal", "query": cleaned or "mesh rashifal", "matched_watchlist": True, "is_rashifal": True}

    return {"kind": "topic", "query": cleaned or raw, "matched_watchlist": False, "is_rashifal": False}
