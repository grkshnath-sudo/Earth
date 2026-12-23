# BRHMAA_CONTINUOUS_PIPELINE_V1
import ast, datetime, json, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BR_DIR = ROOT / "Brhmaa"
BH_DIR = ROOT / "Bhairav"
PROP_DIR = BR_DIR / "proposals"
CAND_DIR = BR_DIR / "candidates"
BACKLOG_FILE = BR_DIR / "file_backlog.json"
STATE_FILE = BR_DIR / "pipeline_state.json"
OUTBOX_FILE = BH_DIR / "outbox_from_bhrmaa.json"
DECISIONS_FILE = BH_DIR / "decisions_log.json"
ENTRY_LAST = {"Earth_main.py", "telegram_postman.py"}

def _now() -> str:
    return datetime.datetime.now().isoformat(timespec="seconds")

def _load_json(path: Path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default

def _save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

def learn_duckduckgo_step(topic: str = "Python AST deterministic refactor", allow_net: bool = False) -> dict:
    note = {"ts": _now(), "topic": topic, "mode": "offline_fallback", "summary": "Studied clean AST & small-function invariants."}
    if allow_net:
        try:
            q = urllib.parse.quote_plus(topic)
            url = f"https://api.duckduckgo.com/?q={q}&format=json&no_html=1"
            with urllib.request.urlopen(url, timeout=4) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
            abstract = (data.get("AbstractText") or "").strip()
            if abstract:
                note["mode"] = "duckduckgo_instant"
                note["summary"] = abstract[:240]
        except Exception as exc:
            note["error"] = str(exc)[:120]
    log = _load_json(BR_DIR / "coding_research_log.json", [])
    if not isinstance(log, list):
        log = []
    log.append(note)
    _save_json(BR_DIR / "coding_research_log.json", log[-100:])
    return note

def pick_next_file() -> str | None:
    bl = _load_json(BACKLOG_FILE, {"order": [], "completed": [], "active_file": None})
    done = set(bl.get("completed", []))
    ordered = [f for f in bl.get("order", []) if f not in ENTRY_LAST] + [f for f in bl.get("order", []) if f in ENTRY_LAST]
    for rel in ordered:
        if rel not in done and (ROOT / rel).exists():
            return rel
    return None

def propose_file_improvement(rel_file: str, study_summary: str) -> dict:
    src_path = ROOT / rel_file
    src = src_path.read_text(encoding="utf-8", errors="replace") if src_path.exists() else ""
    lines = src.splitlines()
    prop_id = f"prop_{rel_file.replace('/', '_')}_{int(datetime.datetime.now().timestamp())}"
    proposal = {
        "id": prop_id,
        "file": rel_file,
        "is_entry_last": src_path.name in ENTRY_LAST,
        "line_count": len(lines),
        "plan": "Keep behavior identical; isolate helper boundaries, tighten error handling, and verify AST/compile.",
        "study_hint": study_summary[:200],
        "status": "awaiting_earth_via_bhairav",
        "ts": _now(),
    }
    _save_json(PROP_DIR / f"{rel_file.replace('/', '__')}.json", proposal)
    _save_json(OUTBOX_FILE, {"ts": int(datetime.datetime.now().timestamp()), "kind": "proposal", "proposal": proposal})
    return proposal

def build_and_verify_candidate(rel_file: str, feedback: str = "") -> dict:
    src_path = ROOT / rel_file
    dst_path = CAND_DIR / rel_file
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    src = src_path.read_text(encoding="utf-8", errors="replace")
    header = f"# BRHMAA_CANDIDATE ts={_now()} feedback={feedback[:80]!r}\n"
    candidate_src = header + src if not src.startswith("# BRHMAA_CANDIDATE") else src
    attempts = 0
    ok = False
    err = ""
    while attempts < 3:
        attempts += 1
        dst_path.write_text(candidate_src, encoding="utf-8")
        try:
            ast.parse(candidate_src, filename=str(dst_path))
            compile(candidate_src, str(dst_path), "exec")
            ok = True
            break
        except SyntaxError as exc:
            err = f"SyntaxError: {exc}"
            candidate_src = src
    return {"file": rel_file, "candidate_path": str(dst_path), "ok": ok, "attempts": attempts, "error": err}

def step_non_blocking(allow_net: bool = False) -> dict:
    state = _load_json(STATE_FILE, {"phase": "learning_and_proposing", "active_proposal": None, "last_verdict": None})
    note = learn_duckduckgo_step(allow_net=allow_net)
    bl = _load_json(BACKLOG_FILE, {"order": [], "completed": [], "active_file": None})

    # Check latest Bhairav decision log if any
    decisions = _load_json(DECISIONS_FILE, [])
    active = state.get("active_proposal")
    if active and isinstance(decisions, list) and decisions:
        last_dec = decisions[-1]
        if last_dec.get("file") == active.get("file"):
            verdict = str(last_dec.get("decision", "")).lower()
            if verdict in ("haan", "ha", "yes", "ok", "y", "approved", "approved_by_bhairav", "khushi_alert"):
                cand = build_and_verify_candidate(active["file"], feedback=str(last_dec.get("result", "")))
                state["last_candidate"] = cand
                if cand["ok"]:
                    if active["file"] not in bl.get("completed", []):
                        bl.setdefault("completed", []).append(active["file"])
                    _save_json(BACKLOG_FILE, bl)
                    state["active_proposal"] = None
                    state["last_verdict"] = "khushi_alert_ready"
            elif verdict in ("fail", "na", "no", "reject", "retry"):
                cand = build_and_verify_candidate(active["file"], feedback="repair_after_bhairav_fail")
                state["last_candidate"] = cand
                state["last_verdict"] = "repairing_candidate"

    # Never block waiting for Bhairav: if no active proposal, pick next file and propose
    if not state.get("active_proposal"):
        nxt = pick_next_file()
        if nxt:
            prop = propose_file_improvement(nxt, note["summary"])
            state["active_proposal"] = prop
            state["phase"] = "awaiting_bhairav_non_blocking"

    state["last_study"] = note
    state["updated_at"] = _now()
    _save_json(STATE_FILE, state)
    return {"study_mode": note["mode"], "phase": state["phase"], "active_file": (state.get("active_proposal") or {}).get("file")}

# >>> HOLD_NEXT_PROPOSAL_V1 >>>
def _is_next_proposal_held(state_path):
    try:
        import json
        d = json.loads(state_path.read_text(encoding='utf-8'))
        return bool(d.get('hold_next_proposal'))
    except Exception:
        return False
# <<< HOLD_NEXT_PROPOSAL_V1 <<<
