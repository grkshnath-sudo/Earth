import json, os, re, sys, time, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Bhutnath.gateway import ask
from earth_digest_helper import format_earth_status_line
from earth_jarvis_reply import jarvis_reply
from Bhutnath.token_manager import load_env
try:
    from Bhairav.guard_router import enforce_scope, init_first_run_acl
except Exception:
    enforce_scope = None
    init_first_run_acl = None

OWNER_DIR = ROOT / "Sunil_Owner"
MEM_FILE = ROOT / "earth_memory.json"
CHAT_LOG = ROOT / "chat_history.jsonl"
INV_FILE = ROOT / "earth_inventory.json"
ALERT_FILE = ROOT / "TOKEN_ALERT.txt"
BHAIRAV_DIR = ROOT / "Bhairav"
BRHMAA_DIR = ROOT / "Brhmaa"
BACKUP_DIR = ROOT / "bhairav_backup"

OWNER_6_FILES = [
    "Sunil_profile.json",
    "Sunil_Soul_and_Mindset.json",
    "Active_Projects_and_Plans.json",
    "Daily_Routines_and_Workflows.json",
    "Technical_and_Personal_Interests.json",
    "Vision_and_Philosophy.json",
]

SKIP_DIRS = {"__pycache__", ".git", ".backups", ".run_logs", "bhairav_backup", "node_modules"}

ROSTER_BRIEF = (
    "Earth: owner/persona; Bhairav: ruler/guard/backup-gate; "
    "Brhmaa: sandbox study/proposals (no Earth edits); Bhutnath: LLM fallback."
)

def _load(p: Path, default):
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default

def _save(p: Path, data):
    if enforce_scope is not None:
        try:
            rel = str(p.resolve().relative_to(ROOT))
            chk = enforce_scope('Earth', rel, 'write')
            if not chk.get('allowed'):
                return
        except Exception:
            pass
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


import re as _re_guard
def _sanitize_reply_for_user(user_text: str, reply_text: str) -> str:
    txt = reply_text or ""
    bad_claims = ("screen par dekho", "screen par nazar", "chupchaap screen", "shoes", "skin problem", "restaurant", "yahan apna summary", "background me process", "background mein process", "screen par la raha", "abhi nikal raha hoon", "thoda waqt laga", "ekdum quick update")
    if any(b in txt.lower() for b in bad_claims):
        txt = "Sach: live screen/UI mere paas nahi hai. Jo topic chahiye uska seedha summary bataoon?"
    want_links = any(w in (user_text or "").lower() for w in ("link", "links", "url", "source", "srot"))
    if not want_links:
        txt = _re_guard.sub(r"https?://\S+", "", txt)
        txt = _re_guard.sub(r"\(\s*\)", "", txt)
        txt = _re_guard.sub(r"\n{3,}", "\n\n", txt).strip()
    return txt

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
            parts.append(f"{fp.stem}:{txt[:110]}")
    return " | ".join(parts)[:620]

def _bhairav_state() -> str:
    has_bak = BACKUP_DIR.exists() and BACKUP_DIR.is_dir()
    snaps = sorted([p.name for p in BACKUP_DIR.iterdir() if p.is_dir()]) if has_bak else []
    alerts = _load(BHAIRAV_DIR / "memory_alerts.json", [])
    pending_fail = alerts[-1] if isinstance(alerts, list) and alerts else None
    q = _load(BRHMAA_DIR / "approvals_queue.json", {})
    p_cnt = len(q.get("pending", [])) if isinstance(q, dict) else 0
    return f"bak={has_bak}({len(snaps)}),brhmaa_pending={p_cnt},fail_alert={bool(pending_fail)}"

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
        geo = json.loads(urllib.request.urlopen(geo_url, timeout=7).read().decode("utf-8"))
        res = geo.get("results") or []
        if not res:
            return ""
        lat, lon = res[0]["latitude"], res[0]["longitude"]
        place = res[0].get("name", city)
        w_url = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode({
            "latitude": lat, "longitude": lon,
            "current": "temperature_2m,apparent_temperature,precipitation,wind_speed_10m",
            "timezone": "Asia/Kolkata",
        })
        w = json.loads(urllib.request.urlopen(w_url, timeout=7).read().decode("utf-8")).get("current", {})
        if not w:
            return ""
        return f"{place}: {w.get('temperature_2m')}C (feels {w.get('apparent_temperature')}C), wind {w.get('wind_speed_10m')}km/h"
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
        root = ET.fromstring(urllib.request.urlopen(req, timeout=8).read())
        items = [(it.findtext("title") or "").strip() for it in root.findall(".//item")[:3]]
        items = [x for x in items if x]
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
            body = json.dumps({"api_key": tavily_key, "query": q, "max_results": 2}).encode("utf-8")
            req = urllib.request.Request("https://api.tavily.com/search", data=body, headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=8) as r:
                data = json.loads(r.read().decode("utf-8"))
            snips = [x.get("content", "").strip() for x in data.get("results", []) if x.get("content")]
            if snips:
                return "Web: " + " / ".join(s[:120] for s in snips[:2])
        except Exception:
            pass
    rss = _google_news_rss(q)
    if rss:
        return rss
    try:
        url = "https://api.duckduckgo.com/?" + urllib.parse.urlencode({"q": q, "format": "json", "no_html": 1, "skip_disambig": 1})
        with urllib.request.urlopen(url, timeout=6) as r:
            data = json.loads(r.read().decode("utf-8"))
        if data.get("AbstractText"):
            return "Info: " + data["AbstractText"][:180]
    except Exception:
        pass
    return ""

def _anti_fake_execution(reply: str, low: str, state: str) -> str:
    fake_pats = (
        r"background mein (?:execution|kaam) (?:finish|poora|chal)",
        r"execute kar (?:rahi|raha) hoon",
        r"complete karke (?:turant|abhi) laati",
        r"saare steps execute",
    )
    if any(re.search(p, reply, re.I) for p in fake_pats) or (
        any(k in low for k in ("prj-01", "prj-00", "execute", "complete", "finish"))
        and any(w in reply.lower() for w in ("background mein", "kar rahi hoon", "kar diya"))
    ):
        return (
            f"Ji Sunil ji, main fake execution nahi bolungi ({state}). "
            "Brhmaa ko Bhairav ke zariye approval/backup gate chahiye; kya main sirf 1-line next step dikhaoon?"
        )
    return reply

def _clean_reply(text: str, want_detail: bool = False) -> str:
    lines = [l.strip() for l in (text or "").splitlines() if l.strip()]
    bad = ("role:", "reply:", "system:", "**hinglish")
    kept = [l for l in lines if not any(l.lower().startswith(b) for b in bad)]
    out = re.sub(r"\*\*|\bEarth_main\.py\b", lambda m: "" if m.group(0) == "**" else "Earth", "\n".join(kept).strip())
    cap = 950 if want_detail else 320
    return out[:cap].strip()

def _jarvis_next_step(low: str, inv: dict, state: str) -> str:
    if any(k in low for k in ("error", "fail", "alert", "token", "403", "404")):
        return "Next: Bhairav fail alert par haan/na dein (restore ya retry)."
    if any(k in low for k in ("bhairav", "brhmaa", "brahma", "backup", "prj-", "aage", "step", "status")):
        return f"Next: {state}; {inv.get('file_count', 0)} files indexed. Pehle bhairav_backup approve karein."
    return ""

# === RADAR_HOOK_V1 ===
try:
    from Radar.earth_hook import maybe_handle_on_demand as _radar_hook
except Exception:
    _radar_hook = None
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


# EARTH_BHAIRAV_CMD_V1
import json as _json_eb, datetime as _dt_eb
from pathlib import Path as _Path_eb

def _earth_handle_bhairav_cmd(user_text: str):
    t = (user_text or "").strip().lower()
    bh_dir = _Path_eb("Bhairav")
    log_path = bh_dir / "approvals_log.json"
    q_path = _Path_eb("Brhmaa/approvals_queue.json")
    bkp_dir = _Path_eb("bhairav_backup")
    if t in ("/backup_status", "backup status", "bhairav backup status"):
        logs = _json_eb.loads(log_path.read_text(encoding="utf-8")) if log_path.exists() else []
        bkp_count = len(list(bkp_dir.glob("*"))) if bkp_dir.exists() else 0
        last = logs[-1] if logs else {}
        return f"Bhairav backup gate: ok | backup_items={bkp_count} | logs={len(logs)} | last={last.get('decision', 'none')}"
    if t.startswith("/approve"):
        parts = user_text.strip().split(maxsplit=1)
        target = parts[1].strip() if len(parts) > 1 else "Radar/intent_resolver.py"
        q = _json_eb.loads(q_path.read_text(encoding="utf-8")) if q_path.exists() else {"pending": [], "approved": [], "deferred_naa": []}
        q["pending"] = [x for x in q.get("pending", []) if x.get("file") != target and x.get("id") != target]
        if target not in q.get("approved", []):
            q.setdefault("approved", []).append(target)
        q["deferred_naa"] = [x for x in q.get("deferred_naa", []) if x != target]
        q_path.write_text(_json_eb.dumps(q, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        logs = _json_eb.loads(log_path.read_text(encoding="utf-8")) if log_path.exists() else []
        logs.append({
            "ts": _dt_eb.datetime.now().isoformat(timespec="seconds"),
            "source": "earth_to_bhairav",
            "file": target,
            "decision": "approved_by_bhairav",
        })
        log_path.write_text(_json_eb.dumps(logs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        _bridge_earth_signal_to_bhairav(user_text, target)
        return f"Earth -> Bhairav approved: {target}"
    # >>> WIRE_BRIDGE_CMD_V1 >>>
    if any(k in t for k in ("backup le lo", "backup lo", "bhairav_backup", "snapshot")):
        res = _bridge_earth_signal_to_bhairav(user_text, "")
        return f"Earth -> Bhairav backup signal: {res}"
    if any(k in t for k in ("approve kar do", "green signal", "bhairav ko approve", "aage badha")):
        res = _bridge_earth_signal_to_bhairav(user_text, "")
        return f"Earth -> Bhairav approval signal: {res}"
    # <<< WIRE_BRIDGE_CMD_V1 <<<
    return None

def handle_message(user_text: str, owner_name: str = "Sunil") -> str:
    _cmd_out = _earth_handle_bhairav_cmd(user_text)
    if _cmd_out is not None:
        return _cmd_out
    # --- JARVIS_TEXT_HOOK ---
    try:
        _j_out = jarvis_reply(user_text, owner_name=owner_name)
        if _j_out:
            return _j_out
    except Exception:
        pass
    env = load_env()
    inv = scan_earth_full()
    state = _bhairav_state()
    if _radar_hook is not None:
        _r = _radar_hook(user_text, state)
        if _r:
            return _r

    mem = _load(MEM_FILE, {"owner": owner_name, "identity": "Earth", "city": "Pune", "facts": {}, "turns": [], "corrections": [], "asked_questions": []})
    facts = mem.setdefault("facts", {})
    txt = (user_text or "").strip()
    low = txt.lower()
    want_detail = any(w in low for w in ("detail", "vistaar", "poora", "pura", "samjhao", "list"))

    if any(k in low for k in ("time", "taim", "samay", "date", "tarikh")):
        ans = f"Ji {owner_name} ji, {datetime.now().strftime('%d %b %Y, %I:%M %p')}."
        mem["turns"].append({"ts": int(time.time()), "u": txt[:200], "a": ans})
        mem["turns"] = mem["turns"][-30:]
        _save(MEM_FILE, mem)
        _append_chat_log(txt, ans)
        return ans

    if any(w in low for w in ("tok", "galat", "sudhar", "mat bolo", "aise mat", "yaad rakhna", "gussa", "badi badi")):
        mem["corrections"].append({"ts": int(time.time()), "note": txt[:160]})
        mem["corrections"] = mem["corrections"][-15:]

    city_m = re.search(r"\b(?:mera shehar|my city|city)\s+([a-zA-Z]{3,20})\b", low)
    if city_m:
        mem["city"] = facts["city"] = city_m.group(1).title()

    gav_m = re.search(r"\b(?:mera gaon|mera gav|village)\s+([a-zA-Z0-9 _-]{3,30})\b", low)
    if gav_m:
        facts["village"] = gav_m.group(1).strip().title()

    # Local-first answers before LLM
    if any(w in low for w in ("scan", "folder", "files", "kitni file", "inventory", "earth me kya")):
        ans = f"{inv['dir_count']} folders, {inv['file_count']} files ({state})."
        mem["turns"].append({"ts": int(time.time()), "u": txt[:200], "a": ans})
        mem["turns"] = mem["turns"][-30:]
        _save(MEM_FILE, mem)
        _append_chat_log(txt, ans)
        return ans

    weather_ctx = _fetch_weather(_extract_city(low, mem.get("city", "Pune"))) if _needs_weather(low) else ""
    if weather_ctx and not _needs_web(low) and not want_detail:
        ans = f"Ji {owner_name} ji, {weather_ctx}."
        mem["turns"].append({"ts": int(time.time()), "u": txt[:200], "a": ans})
        mem["turns"] = mem["turns"][-30:]
        _save(MEM_FILE, mem)
        _append_chat_log(txt, ans)
        return ans

    web_q = f"{txt} {facts['village']}" if (facts.get("village") and any(w in low for w in ("duri", "gaon", "gav", "hospital", "hotel"))) else txt
    web_ctx = _web_search(web_q, env) if _needs_web(low) else ""

    alert_note = ""
    if ALERT_FILE.exists():
        raw = ALERT_FILE.read_text(encoding="utf-8", errors="ignore").strip()
        ALERT_FILE.unlink(missing_ok=True)
        if raw:
            alert_note = f"Alert:{raw.splitlines()[0][:90]}"

    corr_ctx = " | ".join(c["note"] for c in mem["corrections"][-3:])
    hist_ctx = " | ".join(f"U:{t['u'][:40]}->E:{t['a'][:45]}" for t in mem["turns"][-4:])
    style = "2-3 lines max, crisp Hinglish, no fake execution." if not want_detail else "Short structured Hinglish, no fake execution."

    prompt = (
        f"Earth ({owner_name} ji, 'aap'). {style} "
        f"State:{state} | Roster:{ROSTER_BRIEF} | Facts:{json.dumps(facts, ensure_ascii=False)[:140]} | "
        f"Corr:[{corr_ctx}] | Hist:[{hist_ctx}] | Owner:[{_owner_digest()[:320]}] | "
        f"W:{weather_ctx} | Web:{web_ctx} | {alert_note} | Q:{txt}"
    )

    try:
        raw = ask(prompt, task="chat", caller="earth")
        reply = _clean_reply(str(raw), want_detail=want_detail)
    except Exception:
        reply = f"Ji {owner_name} ji, {web_ctx or weather_ctx or f'local state: {state}.'}"

    reply = _anti_fake_execution(reply, low, state)
    nxt = _jarvis_next_step(low, inv, state)
    if nxt and nxt not in reply and len(reply) < 380:
        reply = f"{reply}\n{nxt}"

    mem["turns"].append({"ts": int(time.time()), "u": txt[:200], "a": reply[:320]})
    mem["turns"] = mem["turns"][-30:]
    _save(MEM_FILE, mem)
    _append_chat_log(txt, reply)
    return reply

if __name__ == "__main__":
    print(handle_message(" ".join(sys.argv[1:]) or "Hi"))


# >>> EARTH_BHAIRAV_BRIDGE_V1 >>>
def _resolve_target_file_alias(raw_target: str) -> str:
    import json
    from pathlib import Path
    t = (raw_target or "").strip().replace("\\", "/").lstrip("./")
    if t.endswith("/init.py") or t == "init.py":
        t = t[:-7] + "__init__.py"
    root = Path(__file__).resolve().parent
    outbox = root / "Bhairav" / "outbox_from_bhrmaa.json"
    if outbox.exists():
        try:
            data = json.loads(outbox.read_text(encoding="utf-8"))
            prop_file = ((data.get("proposal") or {}).get("file") or "").strip()
            if prop_file and (not t or prop_file.endswith("/" + t.split("/")[-1])):
                return prop_file
        except Exception:
            pass
    return t or "Bhairav/__init__.py"

def _bridge_earth_signal_to_bhairav(text: str, target: str = ""):
    from Bhairav.bridge import forward_decision_from_earth_main
    low = (text or "").lower()
    rel = _resolve_target_file_alias(target)
    if any(k in low for k in ("backup", "bhairav_backup", "snapshot")):
        return forward_decision_from_earth_main(rel, "haan", action="initial_backup")
    if any(k in low for k in ("approve", "green signal", "haan", "ok", "aage")):
        return forward_decision_from_earth_main(rel, "haan", action="retry")
    return None
# <<< EARTH_BHAIRAV_BRIDGE_V1 <<<
