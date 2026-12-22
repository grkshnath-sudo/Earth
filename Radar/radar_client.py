import html as _html
import re as _re

def _clean_text(s: str) -> str:
    if not s:
        return ""
    txt = _html.unescape(str(s))
    txt = _re.sub(r"<[^>]+>", " ", txt)
    txt = txt.encode("utf-8", errors="ignore").decode("utf-8", errors="ignore")
    return _re.sub(r"\s+", " ", txt).strip()

import json
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
WATCH_FILE = BASE_DIR / "watch_list.json"
SEEN_FILE = BASE_DIR / "seen_ids.json"
DIGEST_FILE = BASE_DIR / "digest.json"


def _fetch_text(url: str, timeout: int = 10) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "EarthRadar/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def load_watchlist() -> dict:
    if not WATCH_FILE.exists():
        return {"people_and_topics": [], "x_handles": [], "rashifal_default_sign": "mesh", "language": "hinglish"}
    return json.loads(WATCH_FILE.read_text(encoding="utf-8"))


def add_watch_name(name: str, handle: str | None = None) -> dict:
    data = load_watchlist()
    clean = name.strip()
    if clean and clean not in data["people_and_topics"]:
        data["people_and_topics"].append(clean)
    if handle:
        h = handle.lstrip("@").strip()
        if h and h not in data["x_handles"]:
            data["x_handles"].append(h)
    WATCH_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return data


def fetch_rss(query: str, lang: str = "hi", limit: int = 5) -> list[dict]:
    q = urllib.parse.quote(query)
    if lang == "hi":
        url = f"https://news.google.com/rss/search?q={q}&hl=hi&gl=IN&ceid=IN:hi"
    else:
        url = f"https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en"
    xml_data = _fetch_text(url)
    root = ET.fromstring(xml_data)
    items = []
    for item in root.findall(".//item")[:limit]:
        title = _clean_text(item.findtext("title") or "")
        link = (item.findtext("link") or "").strip()
        pub = (item.findtext("pubDate") or "").strip()
        items.append({"source": "rss", "title": title, "link": link, "published": pub})
    return items


def fetch_duckduckgo(query: str) -> dict:
    q = urllib.parse.quote(query)
    url = f"https://api.duckduckgo.com/?q={q}&format=json&no_html=1&skip_disambig=1"
    raw = json.loads(_fetch_text(url))
    return {
        "source": "duckduckgo",
        "heading": raw.get("Heading", ""),
        "abstract": _clean_text(raw.get("AbstractText", "")),
        "url": raw.get("AbstractURL", ""),
    }


def fetch_wikipedia(query: str) -> dict:
    for lang in ("hi", "en"):
        title = urllib.parse.quote(query.replace(" ", "_"))
        url = f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{title}"
        try:
            data = json.loads(_fetch_text(url))
            if data.get("extract"):
                return {
                    "source": f"wikipedia_{lang}",
                    "title": data.get("title", query),
                    "extract": _clean_text(data.get("extract", "")),
                    "url": data.get("content_urls", {}).get("desktop", {}).get("page", ""),
                }
        except Exception:
            continue
    return {"source": "wikipedia", "title": query, "extract": "", "url": ""}


def fetch_x_free_fallback(handle: str) -> dict:
    # Official X API free nahi hai; yeh sirf public profile/search link deta hai (no paid key needed).
    h = handle.lstrip("@").strip()
    return {
        "source": "x_public_link",
        "handle": f"@{h}",
        "note": "Free X API unavailable; open public link to check latest post/video.",
        "url": f"https://x.com/{h}",
    }


def research_topic(query: str, include_rashifal: bool = False) -> dict:
    seen = json.loads(SEEN_FILE.read_text(encoding="utf-8")) if SEEN_FILE.exists() else {"ids": []}
    seen_set = set(seen.get("ids", []))

    rss_items = fetch_rss(query, lang="hi", limit=5) or fetch_rss(query, lang="en", limit=5)
    fresh_rss = []
    for it in rss_items:
        key = it["link"] or it["title"]
        if key and key not in seen_set:
            seen_set.add(key)
            fresh_rss.append(it)

    seen["ids"] = list(seen_set)[-500:]
    SEEN_FILE.write_text(json.dumps(seen, indent=2) + "\n", encoding="utf-8")

    ddg = fetch_duckduckgo(query)
    wiki = fetch_wikipedia(query)
    watch = load_watchlist()
    x_links = [fetch_x_free_fallback(h) for h in watch.get("x_handles", [])[:3]]

    rashifal = None
    if include_rashifal:
        rashi = watch.get("rashifal_default_sign", "mesh")
        rashifal = fetch_rss(f"{rashi} rashifal aaj ka", lang="hi", limit=2)

    digest = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "query": query,
        "rss": fresh_rss if fresh_rss else rss_items[:3],
        "duckduckgo": ddg,
        "wikipedia": wiki,
        "x_links": x_links,
        "rashifal": rashifal,
    }
    DIGEST_FILE.write_text(json.dumps(digest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return digest


def handle_user_request(text: str, confirm_add_name: str | None = None) -> str:
    t = text.strip()
    low = t.lower()
    watch = load_watchlist()

    if confirm_add_name:
        add_watch_name(confirm_add_name)
        return f"Hinglish note: '{confirm_add_name}' ko watchlist mein jod diya gaya hai."

    # Naya naam detect karke pehle puchna (agar watchlist mein nahi hai)
    for name in watch.get("people_and_topics", []):
        if name.lower() in low:
            data = research_topic(name, include_rashifal=("rashifal" in low))
            lines = [f"Topic: {name} (Hinglish digest)"]
            if data["wikipedia"]["extract"]:
                lines.append(f"Wiki: {data['wikipedia']['extract'][:240]}...")
            for it in data["rss"][:3]:
                lines.append(f"- {it['title']} ({it['link']})")
            for xl in data["x_links"]:
                lines.append(f"X link: {xl['handle']} -> {xl['url']}")
            if data["rashifal"]:
                lines.append("Rashifal: " + data["rashifal"][0]["title"])
            out = "\n".join(lines)
    want_links = any(w in (text or "").lower() for w in ("link", "links", "url", "source", "srot"))
    return out if want_links else _strip_links(out)

    if "rashifal" in low:
        data = research_topic(watch.get("rashifal_default_sign", "mesh") + " rashifal", include_rashifal=True)
        top = (data["rashifal"] or data["rss"])[:2]
        return "Aaj ka rashifal (on-demand):\n" + "\n".join(f"- {x['title']} ({x['link']})" for x in top)

    # Fallback: general search + ask before adding to watchlist
    data = research_topic(t, include_rashifal=False)
    lines = [
        f"'{t}' watchlist mein nahi tha; maine abhi ke liye check kiya:",
        f"Kya main '{t}' ko aage follow karne ke liye watchlist mein jod doon? (haan/na)",
    ]
    if data["wikipedia"]["extract"]:
        lines.append(f"Wiki: {data['wikipedia']['extract'][:200]}...")
    for it in data["rss"][:2]:
        lines.append(f"- {it['title']} ({it['link']})")
    return _force_no_links("", "\n".join(lines))

from Radar.intent_resolver import resolve_intent as _resolve_intent

def smart_handle_request(text: str) -> str:
    watch = load_watchlist()
    wl = watch.get("people_and_topics", [])
    info = _resolve_intent(text, wl)
    if info["kind"] == "rashifal":
        sign = watch.get("rashifal_default_sign", "mesh")
        data = research_topic(f"{sign} rashifal aaj ka", include_rashifal=True)
        rows = (data.get("rashifal") or data.get("rss") or [])[:3]
        return "Aaj ka rashifal:\n" + "\n".join(f"- {_clean_text(r.get('title',''))} ({r.get('link','')})" for r in rows)
    q = info["query"]
    data = research_topic(q, include_rashifal=info["is_rashifal"])
    lines = [f"{q} (Hinglish digest)"]
    w_ext = (data.get("wikipedia") or {}).get("extract", "")
    if w_ext:
        lines.append(f"Wiki: {_clean_text(w_ext)[:220]}...")
    for r in (data.get("rss") or [])[:3]:
        lines.append(f"- {_clean_text(r.get('title',''))} ({r.get('link','')})")
    if not info["matched_watchlist"] and len(q.split()) <= 3:
        lines.append(f"Note: '{q}' watchlist mein nahi tha; aage track karna ho toh bataiyega.")
    return _force_no_links("", "\n".join(lines))


import re as _re_links

def _strip_links(text: str) -> str:
    if not text:
        return ""
    t = _re_links.sub(r"https?://\S+", "", text)
    t = _re_links.sub(r"\(\s*\)", "", t)
    t = _re_links.sub(r"[ \t]{2,}", " ", t)
    t = _re_links.sub(r"\n{3,}", "\n\n", t)
    return t.strip()

import re as _re_nolink
def _force_no_links(user_text: str, text: str) -> str:
    if not text:
        return ""
    want = any(k in (user_text or "").lower() for k in ("link", "links", "url", "source", "srot"))
    if want:
        return text
    t = _re_nolink.sub(r"\(\s*https?://[^\s)]+\s*\)", "", text)
    t = _re_nolink.sub(r"https?://\S+", "", t)
    t = _re_nolink.sub(r"[ \t]{2,}", " ", t)
    t = _re_nolink.sub(r"\n{3,}", "\n\n", t)
    return t.strip()
