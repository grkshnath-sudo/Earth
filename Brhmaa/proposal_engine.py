import json, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
QUEUE_FILE = HERE / "approvals_queue.json"
LEARN_FILE = HERE / "coding_research_log.json"
STAGING_DIR = HERE / "staging_modules"
PROTECTED_PREFIXES = ("Bhutnath/", "Sunil_Owner/", "Earth/", ".git/")

def _load_q() -> dict:
    if not QUEUE_FILE.exists():
        return {"pending": [], "approved": [], "deferred_naa": []}
    try:
        return json.loads(QUEUE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"pending": [], "approved": [], "deferred_naa": []}

def _save_q(q: dict) -> None:
    QUEUE_FILE.write_text(json.dumps(q, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def is_protected_file(rel_file: str) -> bool:
    norm = (rel_file or "").replace("\\", "/").lstrip("./")
    return any(norm.startswith(p) for p in PROTECTED_PREFIXES)

def pick_one_file(graph: dict) -> str | None:
    q = _load_q()
    done = set(q.get("approved", [])) | {x.get("file") for x in q.get("pending", [])}
    deferred = [f for f in q.get("deferred_naa", []) if f not in done]
    candidates = [k for k in sorted(graph.get("nodes", {}).keys()) if k.endswith(".py") and k not in done and k not in deferred and not is_protected_file(k)]
    if candidates:
        return candidates[0]
    return deferred[0] if deferred else None

def make_proposal(target_file: str, reason: str, research_note: str = "") -> dict:
    q = _load_q()
    prop = {
        "id": f"prop_{int(time.time())}",
        "file": target_file,
        "protected": is_protected_file(target_file),
        "reason": reason[:200],
        "research_hint": research_note[:240],
        "status": "awaiting_bhairav",
    }
    q["pending"] = [prop]
    _save_q(q)
    return prop

def apply_decision(file_rel: str, decision: str) -> dict:
    q = _load_q()
    q["pending"] = [p for p in q.get("pending", []) if p.get("file") != file_rel]
    d = decision.strip().lower()
    if d in ("haan", "ha", "yes", "ok", "y"):
        if file_rel not in q["approved"]:
            q["approved"].append(file_rel)
        q["deferred_naa"] = [f for f in q.get("deferred_naa", []) if f != file_rel]
    else:
        if file_rel not in q["deferred_naa"]:
            q["deferred_naa"].append(file_rel)
    _save_q(q)
    return q

def stage_candidate(rel_file: str, content: str) -> Path:
    STAGING_DIR.mkdir(parents=True, exist_ok=True)
    out = STAGING_DIR / rel_file
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(content, encoding="utf-8")
    return out

def record_study_note(topic: str, summary: str) -> dict:
    items = []
    if LEARN_FILE.exists():
        try:
            items = json.loads(LEARN_FILE.read_text(encoding="utf-8"))
        except Exception:
            items = []
    rec = {"ts": int(time.time()), "topic": topic[:80], "summary": summary[:280]}
    items.append(rec)
    LEARN_FILE.write_text(json.dumps(items[-120:], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return rec
