import json, os, re, sys, time, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Bhutnath.gateway import ask
from Bhutnath.token_manager import load_env

OWNER_DIR = ROOT / "Sunil_Owner"
MEM_FILE = ROOT / "earth_memory.json"
CHAT_LOG = ROOT / "chat_history.jsonl"
INV_FILE = ROOT / "earth_inventory.json"
ROSTER_FILE = ROOT / "earth_roster.json"
ALERT_FILE = ROOT / "TOKEN_ALERT.txt"

OWNER_6_FILES = [
    "Sunil_profile.json",
    "Sunil_Soul_and_Mindset.json",
    "Active_Projects_and_Plans.json",
    "Daily_Routines_and_Workflows.json",
    "Technical_and_Personal_Interests.json",
    "Vision_and_Philosophy.json",
]

SKIP_DIRS = {"__pycache__", ".git", ".backups", ".run_logs", "node_modules"}

ROSTER_BRIEF = (
    "Earth: main persona/command; Postman: Telegram bridge; "
    "Bhutnath: LLM gateway/fallback; Bhairav: guard/alerts; "
    "Brhmaa: builder/scanner/proposals; Sync_Vault: git/cloud backup."
)

def _load(p: Path, default):
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default

def _save(p: Path, data):
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def _append_chat_log(user_txt: str, reply_txt: str):
    rec = {"ts": int(time.time()), "iso": datetime.now().isoformat(timespec="seconds"), "u": user_txt, "e": reply_txt}
    with CHAT_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")

def scan_earth_full() -> dict:
    files, dirs = [], []
    for root, dnames, fnames in os.walk(ROOT):
        dnames[:] = [d for d in dnames if d not in SKIP_DIRS and not d.startswith(".")]
        rel_root = Path(root).relative_to(ROOT)
        for d in sorted(dnames):
            dirs.append(str(rel_root / d) if str(rel_root) != "." else d)
        for f in sorted(fnames):
            if f.startswith("."):
                continue
            rel = str(rel_root / f) if str(rel_root) != "." else f
            try:
                sz = (Path(root) / f).stat().st_size
            except Exception:
                sz = 0
            files.append({"path": rel, "bytes": sz})
    inv = {"scanned_at": int(time.time()), "dir_count": len(dirs), "file_count": len(files), "dirs": dirs[:200], "files": files[:400]}
    _save(INV_FILE, inv)
    return inv

def _owner_digest() -> str:
    parts = []
    for name in OWNER_6_FILES:
        fp = OWNER_DIR / name
        if fp.exists():
            txt = re.sub(r"\s+", " ", fp.read_text(encoding="utf-8", errors="ignore")).strip()
            parts.append(f"{fp.stem}:{txt[:140]}")
    return " | ".join(parts)[:750]

def _needs_weather(low: str) -> bool:
    return any(k in low for k in ("mausam", "mosam", "weather", "barish", "garmi", "thand", "temp", "temperature"))

def _extract_city(low: str, default_city: str) -> str:
    m = re.search(r"\b(?:in|of|ka|ki|ke)\s+([a-zA-Z]{3,20})\b", low)
    if m:
        cand = m.group(1).lower()
        if cand not in ("aaj", "abhi", "kya", "status", "news", "trend", "india", "mera", "mere"):
            return cand.title()
    return default_city

def _fetch_weather(city: str) -> str:
    try:
        geo_url = "https://geocoding-api.open-meteo.com/v1/search?" + urllib.parse.urlencode({"name": city, "count": 1})
        geo = json.loads(urllib.request.urlopen(geo_url, timeout=8).read().decode("utf-8"))
        res = (geo.get("results") or [])
        if not res:
            return ""
        lat, lon = res[0]["latitude"], res[0]["longitude"]
        place = res[0].get("name", city)
        w_url = (
            "https://api.open-meteo.com/v1/forecast?"
            + urllib.parse.urlencode({
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,apparent_temperature,precipitation,wind_speed_10m",
                "timezone": "Asia/Kolkata",
            })
        )
        w = json.loads(urllib.request.urlopen(w_url, timeout=8).read().decode("utf-8")).get("current", {})
        if not w:
            return ""
        return f"Weather({place}): {w.get('temperature_2m')}C (feels {w.get('apparent_temperature')}C), rain={w.get('precipitation')}mm, wind={w.get('wind_speed_10m')}km/h"
    except Exception:
        return ""

def _needs_web(low: str) -> bool:
    keys = (
        "news", "khabar", "trend", "trending", "rajniti", "politics", "election",
        "latest", "live", "status", "update", "price", "rate", "score", "match",
        "search", "google", "kaun", "kya chal raha", "modi", "pm", "government",
        "sarkar", "duri", "distance", "hospital", "hotel"
    )
    return any(k in low for k in keys)

def _google_news_rss(query: str) -> str:
    try:
        q = urllib.parse.quote(f"{query} India")
        url = f"https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        xml_data = urllib.request.urlopen(req, timeout=9).read()
        root = ET.fromstring(xml_data)
        items = []
        for item in root.findall(".//item")[:3]:
            title = (item.findtext("title") or "").strip()
            if title:
                items.append(title)
        return "News: " + " | ".join(items) if items else ""
    except Exception:
        return ""

def _web_search(query: str, env: dict) -> str:
    q = query.strip()
    if not q:
        return ""
    tavily_key = env.get("TAVILY_API_KEY", "").strip()
    if tavily_key:
        try:
            body = json.dumps({"api_key": tavily_key, "query": q, "max_results": 3}).encode("utf-8")
            req = urllib.request.Request("https://api.tavily.com/search", data=body, headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=9) as r:
                data = json.loads(r.read().decode("utf-8"))
            snips = [x.get("content", "").strip() for x in data.get("results", []) if x.get("content")]
            if snips:
                return "Tavily: " + " / ".join(s[:140] for s in snips[:2])
        except Exception:
            pass
    rss = _google_news_rss(q)
    if rss:
        return rss
    try:
        url = "https://api.duckduckgo.com/?" + urllib.parse.urlencode({"q": q, "format": "json", "no_html": 1, "skip_disambig": 1})
        with urllib.request.urlopen(url, timeout=7) as r:
            data = json.loads(r.read().decode("utf-8"))
        parts = []
        if data.get("AbstractText"):
            parts.append(data["AbstractText"][:200])
        for t in data.get("RelatedTopics", [])[:2]:
            if isinstance(t, dict) and t.get("Text"):
                parts.append(t["Text"][:110])
        if parts:
            return "DDG: " + " / ".join(parts)
    except Exception:
        pass
    return ""


def _jarvis_next_step(low: str, inv: dict) -> str:
    if any(k in low for k in ("error", "fail", "bug", "fix", "token", "alert", "403", "404")):
        return "Next: `~/Earth/TOKEN_ALERT.txt` aur `~/Earth/postman.log` ki aakhiri 15 lines check karein."
    if any(k in low for k in ("brhmaa", "brahma", "bhairav", "sync", "backup", "status", "aage", "step", "plan")):
        return f"Next: {inv.get('file_count',0)} files synced hain; ab pending approvals ya live test run karein."
    return ""

def _clean_reply(text: str, want_detail: bool = False) -> str:
    lines = [l.strip() for l in (text or "").splitlines() if l.strip()]
    bad = ("role:", "reply:", "system:", "**hinglish")
    kept = [l for l in lines if not any(l.lower().startswith(b) for b in bad)]
    out = "\n".join(kept).strip() or (text or "").strip()
    out = re.sub(r"\bEarth_main\.py\b", "Earth", out)
    cap = 1100 if want_detail else 420
    return out[:cap]

def handle_message(user_text: str, owner_name: str = "Sunil") -> str:
    env = load_env()
    inv = scan_earth_full()
    mem = _load(MEM_FILE, {"owner": owner_name, "identity": "Earth", "city": "Pune", "facts": {}, "turns": [], "corrections": [], "asked_questions": []})
    facts = mem.setdefault("facts", {})
    txt = (user_text or "").strip()
    low = txt.lower()
    want_detail = any(w in low for w in ("detail", "vistaar", "poora", "pura", "samjhao", "list"))

    if any(k in low for k in ("time", "taim", "samay", "date", "tarikh")):
        now_s = datetime.now().strftime("%d %b %Y, %I:%M %p")
        ans = f"Ji {owner_name} ji, abhi {now_s} hai."
        mem["turns"].append({"ts": int(time.time()), "u": txt[:240], "a": ans})
        mem["turns"] = mem["turns"][-30:]
        _save(MEM_FILE, mem)
        _append_chat_log(txt, ans)
        return ans

    if any(w in low for w in ("tok", "galat", "sudhar", "mat bolo", "aise mat", "yaad rakhna", "gussa", "badi badi")):
        mem["corrections"].append({"ts": int(time.time()), "note": txt[:180]})
        mem["corrections"] = mem["corrections"][-15:]

    city_m = re.search(r"\b(?:mera shehar|my city|city)\s+([a-zA-Z]{3,20})\b", low)
    if city_m:
        mem["city"] = city_m.group(1).title()
        facts["city"] = mem["city"]

    gav_m = re.search(r"\b(?:mera gaon|mera gav|village)\s+([a-zA-Z0-9 _-]{3,30})\b", low)
    if gav_m:
        facts["village"] = gav_m.group(1).strip().title()

    scan_answer = ""
    if any(w in low for w in ("scan", "folder", "files", "kitni file", "inventory", "earth me kya")):
        top_files = ", ".join(x["path"] for x in inv["files"][:10])
        scan_answer = f"Scan: {inv['dir_count']} folders, {inv['file_count']} files ({top_files})."

    weather_ctx = _fetch_weather(_extract_city(low, mem.get("city", "Pune"))) if _needs_weather(low) else ""
    web_query = txt
    if facts.get("village") and any(w in low for w in ("duri", "gaon", "gav", "hospital", "hotel")):
        web_query = f"{txt} {facts['village']}"
    web_ctx = _web_search(web_query, env) if _needs_web(low) else ""

    roster_ctx = ROSTER_BRIEF if any(k in low for k in ("bhairav", "brhmaa", "brahma", "bhutnath", "postman", "sync", "roster", "janti")) else ""
    owner_ctx = _owner_digest()
    corr_ctx = " | ".join(c["note"] for c in mem["corrections"][-4:])
    hist_ctx = " | ".join(f"U:{t['u'][:55]}->E:{t['a'][:65]}" for t in mem["turns"][-6:])
    facts_ctx = json.dumps(facts, ensure_ascii=False)[:220]

    alert_note = ""
    if ALERT_FILE.exists():
        raw = ALERT_FILE.read_text(encoding="utf-8", errors="ignore").strip()
        ALERT_FILE.unlink(missing_ok=True)
        if raw:
            alert_note = f"Alert:{raw.splitlines()[0][:120]}"

    style_rule = "Jarvis-style crisp Hinglish (2-4 lines max) + 1 concrete next step when useful." if not want_detail else "Clear, structured Hinglish with concrete next steps."
    prompt = (
        f"Tum Earth ho — pyari, samajhdar, narm-dil ladki jo {owner_name} ji se poori izzat ('aap') se baat karti hai. "
        f"{style_rule} Corrections aur pichli chat maano. Live data ho toh usse seedha jawab do; jhootha 'browsing nahi hai' mat bolo. "
        f"Facts:{facts_ctx} | Roster:{roster_ctx} | Corrections:[{corr_ctx}] | Owner:[{owner_ctx}] | "
        f"Chat:[{hist_ctx}] | {scan_answer} | {weather_ctx} | {web_ctx} | {alert_note} | Msg:{txt}"
    )

    try:
        raw = ask(prompt, task="chat", caller="earth")
        reply = _clean_reply(str(raw), want_detail=want_detail)
    except Exception:
        reply = f"Ji {owner_name} ji, {weather_ctx or web_ctx or 'abhi bahar se jawab aane mein thodi der ho rahi hai.'}"

    next_step = _jarvis_next_step(low, inv)
    if scan_answer and scan_answer not in reply:
        reply = f"{reply}\n{scan_answer}"
    if next_step and next_step not in reply and len(reply) < 520:
        reply = f"{reply}\n{next_step}"

    mem["turns"].append({"ts": int(time.time()), "u": txt[:240], "a": reply[:420]})
    mem["turns"] = mem["turns"][-30:]
    _save(MEM_FILE, mem)
    _append_chat_log(txt, reply)
    return reply

if __name__ == "__main__":
    print(handle_message(" ".join(sys.argv[1:]) or "Hi"))
