# BRHMAA_CANDIDATE ts=2026-12-23T14:54:13 feedback="{'status': 'completed_khushi', 'sandbox': {'ok': True, 'file': 'Bhairav/guard_ro"
import json, os, shutil, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BHAIRAV_DIR = ROOT / "Bhairav"
BACKUP_DIR = ROOT / "bhairav_backup"
ALERT_FILE = BHAIRAV_DIR / "memory_alerts.json"
BUS_FILE = BHAIRAV_DIR / "bus_events.json"
MUTED_FILE = BHAIRAV_DIR / "muted_alerts.json"
LOCKS_FILE = BHAIRAV_DIR / "locked_files.json"
ACL_FILE = BHAIRAV_DIR / "folder_acl.json"
MANIFEST_FILE = ROOT / ".sync_state" / "sync_manifest.json"
SKIP_DIRS = {".git", "__pycache__", ".backups", ".run_logs", "bhairav_backup", "node_modules"}

DEFAULT_ACL = {
    "locked_on_first_run": False,
    "actors": {
        "Sunil": {"read": ["*"], "write": ["*"]},
        "Bhairav": {"read": ["*"], "write": ["*"]},
        "Earth": {"read": ["*"], "write": ["earth_memory.json", "chat_history.jsonl", "earth_inventory.json", "owner_digest.json", "TOKEN_ALERT.txt"]},
        "Brhmaa": {"read": ["Brhmaa/", "Bhairav/", "Praneel/", "Sync_Vault/"], "write": ["Brhmaa/"]},
        "Praneel": {"read": ["Sunil_Owner/", "Praneel/", "Bhairav/"], "write": ["Praneel/"]},
        "Bhutnath": {"read": ["Bhutnath/", "Bhairav/"], "write": ["Bhutnath/"]},
        "Sync_Vault": {"read": ["Sync_Vault/", "Bhairav/", ".sync_state/"], "write": ["Sync_Vault/", ".sync_state/"]},
    },
}

def _load(p: Path, default):
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default

def _save(p: Path, data) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def route_event(source: str, target: str, kind: str, data: dict) -> dict:
    ev = {"ts": int(time.time()), "from": source, "to": target, "kind": kind, "data": data}
    events = _load(BUS_FILE, [])
    if not isinstance(events, list):
        events = []
    events.append(ev)
    _save(BUS_FILE, events[-250:])
    return ev

def _push_alert(payload: dict) -> dict:
    alerts = _load(ALERT_FILE, [])
    if not isinstance(alerts, list):
        alerts = []
    alerts.append({"ts": int(time.time()), **payload})
    _save(ALERT_FILE, alerts[-100:])
    return payload

def init_first_run_acl() -> dict:
    acl = _load(ACL_FILE, None)
    if not isinstance(acl, dict) or not acl.get("actors"):
        acl = dict(DEFAULT_ACL)
        acl["locked_on_first_run"] = True
        acl["locked_at"] = int(time.time())
        _save(ACL_FILE, acl)
        route_event("Bhairav", "all", "acl_locked_first_run", {"actors": list(acl["actors"].keys())})
    return acl

def _match_rule(rel_norm: str, patterns: list) -> bool:
    for pat in patterns or []:
        if pat == "*":
            return True
        if pat.endswith("/") and rel_norm.startswith(pat):
            return True
        if rel_norm == pat:
            return True
    return False

def enforce_scope(actor: str, target_rel: str, mode: str = "write") -> dict:
    acl = init_first_run_acl()
    norm = (target_rel or "").replace("\\", "/").lstrip("./")
    actor_name = (actor or "").strip()
    rule = acl.get("actors", {}).get(actor_name)
    if not rule:
        res = fail_file_stop_and_alert(norm or actor_name, f"Unknown actor '{actor_name}' tried {mode}")
        return {"ok": False, "allowed": False, "reason": "unknown_actor", "lock": res}
    allowed_list = rule.get("read" if mode == "read" else "write", [])
    if _match_rule(norm, allowed_list):
        return {"ok": True, "allowed": True, "actor": actor_name, "target": norm, "mode": mode}
    res = fail_file_stop_and_alert(norm or actor_name, f"Scope violation: {actor_name} cannot {mode} '{norm}'")
    return {"ok": False, "allowed": False, "actor": actor_name, "target": norm, "mode": mode, "lock": res}

def find_backup_dir() -> Path | None:
    return BACKUP_DIR if BACKUP_DIR.exists() and BACKUP_DIR.is_dir() else None

def backup_status() -> dict:
    bdir = find_backup_dir()
    if bdir is None:
        ev = route_event("Bhairav", "Earth", "backup_folder_missing", {"msg": "bhairav_backup folder missing"})
        return {"has_backup_folder": False, "path": None, "event": ev}
    snaps = sorted([p.name for p in bdir.iterdir() if p.is_dir()])
    return {"has_backup_folder": True, "path": str(bdir), "snapshots": snaps[-10:]}

def request_initial_project_backup() -> dict:
    st = backup_status()
    if not st["has_backup_folder"]:
        return {"ok": False, "error": "backup_folder_missing"}
    ev = route_event("Bhairav", "Earth", "ask_initial_backup_approval", {
        "msg": "Pehli baar project ka backup bhairav_backup mein lene ke liye haan/na?"
    })
    return {"ok": True, "awaiting_earth": True, "event": ev}

def take_project_backup_approved_by_earth(earth_approved: bool, label: str = "init") -> dict:
    if not earth_approved:
        return {"ok": False, "blocked": "earth_approval_required"}
    st = backup_status()
    if not st["has_backup_folder"]:
        return {"ok": False, "error": "backup_folder_missing"}
    snap_dir = BACKUP_DIR / f"snapshot_{int(time.time())}_{label}"
    snap_dir.mkdir(parents=True, exist_ok=True)
    copied = 0
    for r, dnames, fnames in os.walk(ROOT):
        dnames[:] = [d for d in dnames if d not in SKIP_DIRS and not d.startswith(".")]
        rel_r = Path(r).relative_to(ROOT)
        for fn in fnames:
            if fn.startswith("."):
                continue
            src = Path(r) / fn
            dst = snap_dir / rel_r / fn
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            copied += 1
    ev = route_event("Bhairav", "Earth", "backup_completed", {"snapshot": str(snap_dir), "files": copied})
    return {"ok": True, "snapshot": str(snap_dir), "files": copied, "event": ev}

def fail_file_stop_and_alert(rel_file: str, reason: str) -> dict:
    locks = _load(LOCKS_FILE, {})
    locks[rel_file] = {"ts": int(time.time()), "state": "stopped_failed", "reason": reason[:240], "auto_restored": False}
    _save(LOCKS_FILE, locks)
    alert = _push_alert({
        "kind": "fail_needs_approval",
        "file": rel_file,
        "reason": reason[:240],
        "earth_prompt": f"Bhairav alert: '{rel_file}' fail aur stop hai. Backup restore ya Brhmaa retry ke liye haan/na?",
    })
    route_event("Bhairav", "Earth", "fail_stop_alert", alert)
    route_event("Bhairav", "Brhmaa", "file_stopped_awaiting_earth", {"file": rel_file, "reason": reason[:200]})
    return {"ok": True, "state": "stopped_failed", "alert": alert}

def restore_from_backup_approved_by_earth(rel_file: str, earth_approved: bool) -> dict:
    if not earth_approved:
        return {"ok": False, "blocked": "earth_approval_required"}
    if find_backup_dir() is None:
        return {"ok": False, "error": "backup_folder_missing"}
    snaps = sorted([p for p in BACKUP_DIR.iterdir() if p.is_dir()], reverse=True)
    src = None
    for s in snaps:
        cand = s / rel_file
        if cand.is_file():
            src = cand
            break
    if src is None:
        return {"ok": False, "error": "file_not_in_backup", "file": rel_file}
    dst = ROOT / rel_file
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    locks = _load(LOCKS_FILE, {})
    locks.pop(rel_file, None)
    _save(LOCKS_FILE, locks)
    ev = route_event("Bhairav", "Earth", "backup_restored", {"file": rel_file, "from": str(src)})
    return {"ok": True, "restored": rel_file, "from": str(src), "event": ev}

def send_retry_to_brhmaa_approved_by_earth(rel_file: str, earth_approved: bool, feedback: str = "") -> dict:
    if not earth_approved:
        return {"ok": False, "blocked": "earth_approval_required"}
    ev = route_event("Bhairav", "Brhmaa", "retry_fix_approved", {"file": rel_file, "feedback": feedback[:240]})
    return {"ok": True, "file": rel_file, "event": ev}

def khushi_alert(rel_file: str, note: str = "verified") -> dict:
    route_event("Bhairav", "Earth", "khushi_alert", {"file": rel_file, "note": note})
    return route_event("Bhairav", "Brhmaa", "khushi_alert", {"file": rel_file, "note": note})

def mark_normal(key: str, reason: str = "Earth marked normal") -> dict:
    muted = _load(MUTED_FILE, {})
    muted[key] = {"ts": int(time.time()), "reason": reason}
    _save(MUTED_FILE, muted)
    return route_event("Earth", "Bhairav", "mark_normal", {"key": key, "reason": reason})

def hook_register_for_workers(rel_path: str, destination: str = "git", owner: str = "Bhairav") -> dict:
    manifest = _load(MANIFEST_FILE, {"updated_at": 0, "items": {}})
    if not isinstance(manifest, dict):
        manifest = {"updated_at": 0, "items": {}}
    entry = {"destination": destination, "registered_by": owner, "ts": int(time.time())}
    manifest.setdefault("items", {})[rel_path] = entry
    manifest["updated_at"] = int(time.time())
    _save(MANIFEST_FILE, manifest)
    route_event("Bhairav", "workers", "register_item", {"path": rel_path, **entry})
    return entry
