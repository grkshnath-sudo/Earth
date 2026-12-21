import urllib.parse, urllib.request

def search_free_no_key(query: str, limit: int = 3) -> list[dict]:
    # Free/no-key placeholder hook; later .env search key can plug in here.
    q = urllib.parse.quote_plus(query)
    url = f"https://duckduckgo.com/html/?q={q}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=4) as resp:
            html = resp.read().decode("utf-8", errors="ignore")
        return [{"query": query, "source": "ddg_html", "bytes": len(html), "limit": limit}]
    except Exception as e:
        return [{"query": query, "source": "offline_or_blocked", "note": str(e)[:120]}]
