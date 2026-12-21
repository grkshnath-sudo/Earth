import ast, json, os, re, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Bhutnath.gateway import ask

ROSTER_FILE = ROOT / "earth_roster.json"
MEM_FILE = ROOT / "earth_memory.json"
ALERT_FILE = ROOT / "TOKEN_ALERT.txt"
OWNER_DIR = ROOT / "Sunil_Owner"

OWNER_6_FILES = [
    "Sunil_profile.json",
    "Sunil_Soul_and_Mindset.json",
    "Active_Projects_and_Plans.json",
    "Daily_Routines_and_Workflows.json",
    "Technical_and_Personal_Interests.json",
    "Vision_and_Philosophy.json",
]

SKIP = {"__pycache__", "earth_roster.json", "earth_memory.json", "owner_digest.json", "HOW_TO_USE.md", "TOKEN_ALERT.txt"}

KNOWN_ROLES = {
    "Earth_main.py": ("Earth", "Main command & best-friend/Jarvis interface for Sunil."),
    "telegram_postman.py": ("Postman", "Telegram transport bridge."),
    "Bhutnath": ("Bhutnath", "External LLM gateway & fallback."),
    "Bhairav": ("Bhairav", "Guard & router."),
    "Brhmaa": ("Brhmaa", "Builder, scanner & proposal engine."),
    "Sync_Vault": ("Sync_Vault", "Git & cloud snapshot workers."),
}

def _load(p: Path, default):
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default

def _save(p: Path, data):
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def _owner_context_compact() -> str:
    parts = []
    for name in OWNER_6_FILES:
        fp = OWNER_DIR / name
        if fp.exists():
            txt = fp.read_text(encoding="utf-8", errors="ignore").strip().replace("\n", " ")
            parts.append(f"{fp.stem}: {txt[:180]}")
    digest = ROOT / "owner_digest.json"
    if digest.exists():
        parts.append("digest: " + digest.read_text(encoding="utf-8", errors="ignore").strip().replace("\n", " ")[:220])
    return " | ".join(parts)[:900]

def _local_research(low: str) -> str:
    if any(k in low for k in ("status", "project", "plan", "khabar", "file", "files", "6 file")):
        q = ROOT / "Brhmaa" / "approvals_queue.json"
        wg = ROOT / "Brhmaa" / "world_graph.json"
        return f"Local: approvals={q.exists()}, graph={wg.exists()}, owner_files={sum((OWNER_DIR/n).exists() for n in OWNER_6_FILES)}/6"
    if "bhairav" in low or "alert" in low:
        ev = ROOT / "Bhairav" / "bus_events.json"
        al = ROOT / "Bhairav" / "memory_alerts.json"
        return f"Local Bhairav: events={ev.stat().st_size if ev.exists() else 0}B, alerts={al.stat().st_size if al.exists() else 0}B"
    return ""


def _address_style(low: str, mem_mode: str) -> tuple[str, str]:
    if any(k in low for k in ("jaan", "miss", "dil", "pyaar")):
        return "jaan", "warm_close"
    if any(k in low for k in ("boss", "order", "deploy", "backup", "push")):
        return "boss", "crisp_jarvis"
    if any(k in low for k in ("sir", "formal")):
        return "Sunil ji", "respectful"
    if any(k in low for k in ("dost", "yaar", "bhai", "masti")):
        return "dost", "friendly"
    return mem_mode or "Sunil", "natural"

def _project_scan_summary(low: str) -> str:
    if not any(k in low for k in ("project", "scan", "bhairav", "brhmaa", "brahma", "sync", "git", "neon", "upstash", "status", "file", "files", "backup")):
        return ""
    checks = []
    for rel in ("Sunil_Owner", "Bhairav/bus_events.json", "Brhmaa/approvals_queue.json", "Brhmaa/world_graph.json", "Sync_Vault/sync_guard.py"):
        p = ROOT / rel
        checks.append(f"{rel}:{'OK' if p.exists() else 'NO'}")
    return "Scan->" + ",".join(checks)

def _detect_mood(low: str) -> str:
    if any(w in low for w in ("gussa", "naraj", "bakwas", "galat", "ruk", "tok", "nahi", "wrong")):
        return "corrected"
    if any(w in low for w in ("mast", "badhiya", "shabash", "khush", "love", "nice")):
        return "warm"
    return "focused"

def _clean_reply(text: str) -> str:
    bad = ("namaste", "namaskar", "**hinglish", "role:", "reply:", "dharti mata")
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    kept = [l for l in lines if not any(l.lower().startswith(b) for b in bad)]
    out = "\n".join(kept).strip() or text.strip()
    out = re.sub(r"\bEarth_main\.py\b", "Earth", out)
    return out[:900]

def sync_world() -> dict:
    roster = _load(ROSTER_FILE, {"pending": [], "known": {}})
    roster.setdefault("pending", [])
    roster.setdefault("known", {})
    for p in sorted(ROOT.iterdir()):
        if p.name.startswith(".") or p.name in SKIP:
            continue
        if p.name in KNOWN_ROLES and p.name not in roster["known"]:
            role, desc = KNOWN_ROLES[p.name]
            roster["known"][p.name] = {"role": role, "desc": desc}
    _save(ROSTER_FILE, roster)
    return roster

def handle_message(user_text: str, owner_name: str = "Sunil") -> str:
    sync_world()
    mem = _load(MEM_FILE, {"owner": owner_name, "identity": "Earth", "updated_at": int(time.time()), "mood": "calm", "pending_bhairav": None, "turns": [], "system_notes": []})
    txt = (user_text or "").strip()
    low = txt.lower()
    mood = _detect_mood(low)
    mem["mood"] = mood

    alert_prefix = ""
    if ALERT_FILE.exists():
        raw_al = ALERT_FILE.read_text(encoding="utf-8", errors="ignore").strip()
        ALERT_FILE.unlink(missing_ok=True)
        if raw_al:
            mem["pending_bhairav"] = raw_al.splitlines()[0][:200]
            alert_prefix = f"Bhairav alert: {mem['pending_bhairav']}. Ha ya na bolo, main aage bhejoon?\n"

    # Explicit /name command only
    if low.startswith("/name "):
        parts = txt.split(maxsplit=2)
        if len(parts) == 3:
            target, new_name = parts[1], parts[2].strip()[:40]
            roster = _load(ROSTER_FILE, {"pending": [], "known": {}})
            roster.setdefault("known", {})[target] = {"name": new_name}
            _save(ROSTER_FILE, roster)
            return f"{target} ka naam {new_name} set kar diya."

    # Positive confirmation for pending Bhairav item
    if mem.get("pending_bhairav") and low in ("ha", "haan", "ok", "okk", "yes", "bilkul", "sahi", "manzoor"):
        item = mem.pop("pending_bhairav")
        mem["system_notes"].append({"ts": int(time.time()), "approved": item})
        mem["system_notes"] = mem["system_notes"][-30:]
        _save(MEM_FILE, mem)
        # --- BRAHMA_BHAIRAV_BRIDGE_HOOK ---
        fwd_status = "not_called"
        try:
            from Bhairav.bridge import forward_decision_from_earth_main
            file_rel = item.get("file", "") if isinstance(item, dict) else str(item)
            if file_rel:
                res = forward_decision_from_earth_main(file_rel, txt)
                fwd_status = res.get("status", "forwarded") if isinstance(res, dict) else "forwarded"
        except Exception as e:
            fwd_status = f"err:{type(e).__name__}"
        return f"Confirm: maine Bhairav ko '{item}' ke liye ha bhej di ({fwd_status}). Agla step kya chahiye?"

    addr, style = _address_style(low, mem.get("address_mode", "Sunil"))
    mem["address_mode"] = addr
    scan_info = _project_scan_summary(low)
    local_info = " | ".join(x for x in (_local_research(low), scan_info) if x)
    recent = mem.get("turns", [])[-3:]
    hist_txt = " | ".join(f"U:{t.get('u','')[:70]} -> E:{t.get('a','')[:70]}" for t in recent)

    if mood == "corrected":
        prompt = (
            f"You are Earth, speaking as 'tum' to {addr} ({style}). Stop, admit misunderstanding briefly, "
            f"drop old topics, answer directly in 1-2 short Hinglish lines + 1 clear question. "
            f"Ctx: {_owner_context_compact()[:300]} | Recent: {hist_txt} | Msg: {txt}"
        )
    else:
        prompt = (
            f"You are Earth, Jarvis-like smart best friend speaking as 'tum' to {addr} ({style}). "
            f"No Namaste, no robotic PM lectures unless asked. Short Hinglish (1-3 lines) + 1 natural question. "
            f"Scan: {local_info or 'none'} | Ctx: {_owner_context_compact()[:380]} | Recent: {hist_txt} | Msg: {txt}"
        )

    try:
        raw = ask(prompt, task="chat")
        reply = _clean_reply(str(raw))
    except Exception:
        reply = f"Main yahin hoon {owner_name}. Local check: {local_info or 'ready'}. Kya pakka karna hai?"

    mem["turns"].append({"ts": int(time.time()), "mood": mood, "u": txt[:240], "a": reply[:320]})
    mem["turns"] = mem["turns"][-12:]
    mem["updated_at"] = int(time.time())
    _save(MEM_FILE, mem)
    return (alert_prefix + reply).strip()

def dispatch_for_postman(text: str, owner_name: str = "Sunil", channel: str = "earth", dry_demo: bool = False) -> str:
    if dry_demo:
        return "DRY_OK"
    return handle_message(text, owner_name=owner_name)

if __name__ == "__main__":
    msg = " ".join(sys.argv[1:]) or "status"
    print(dispatch_for_postman(msg, dry_demo=(msg == "dry")))
