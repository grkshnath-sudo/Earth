import json, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BHAIRAV_DIR = ROOT / "Bhairav"
ALERT_FILE = BHAIRAV_DIR / "memory_alerts.json"
BUS_FILE = BHAIRAV_DIR / "bus_events.json"
MANIFEST_FILE = ROOT / ".sync_state" / "sync_manifest.json"
MUTED_FILE = BHAIRAV_DIR / "muted_alerts.json"

BACKUP_FOLDER_NAMES = ("bhairav backup", "bhairav_backup")

def find_backup_dir() -> Path | None:
    """Bhairav kabhi bhi backup folder nahi banata; sirf Earth ke andar maujood folder dhoondhta hai."""
    for name in BACKUP_FOLDER_NAMES:
        p = ROOT / name
        if p.exists() and p.is_dir():
            return p
    return None

def backup_status() -> dict:
    bdir = find_backup_dir()
    if bdir is None:
        ev = route_event("Bhairav", "Earth", "backup_folder_missing", {
            "msg": "Earth me bhairav backup folder do; main khud nahi banaunga."
        })
        return {"has_backup_folder": False, "path": None, "event": ev}
    return {"has_backup_folder": True, "path": str(bdir)}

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
    _save(BUS_FILE, events[-200:])
    return ev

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

def _import_worker(mod_name: str):
    for prefix in ("Sync_Vault.", ""):
        try:
            return __import__(prefix + mod_name, fromlist=["*"])
        except Exception:
            continue
    raise ImportError(f"Worker not found: {mod_name}")

def hook_worker_command(action: str, emergency: bool = False) -> dict:
    if action == "push":
        gw = _import_worker("git_worker")
        return gw.push(emergency=emergency)
    if action == "pull":
        gw = _import_worker("git_worker")
        return gw.pull()
    if action == "brain_sync":
        cw = _import_worker("cloud_brain_worker")
        return cw.sync_all(emergency=emergency)
    if action == "emergency":
        gw = _import_worker("git_worker")
        cw = _import_worker("cloud_brain_worker")
        return {"brain": cw.sync_all(emergency=True), "git_branch": gw.push(emergency=True)}
    return {"ok": False, "error": "unknown_action"}


# --- SHADOW_ONE_FILE_ROLLBACK ---
SHADOW_DIR = ROOT / "Brhmaa/.rollback_one"

def shadow_backup_file(rel_file: str) -> dict:
    src = ROOT / rel_file
    if not src.exists() or not src.is_file():
        return {"ok": False, "error": "missing_source", "file": rel_file}
    dst = SHADOW_DIR / rel_file
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(src.read_bytes())
    route_event("Bhairav", "Brhmaa", "shadow_backup", {"file": rel_file})
    return {"ok": True, "file": rel_file, "shadow": str(dst)}

def rollback_shadow_file(rel_file: str) -> dict:
    src = SHADOW_DIR / rel_file
    dst = ROOT / rel_file
    if not src.exists():
        return {"ok": False, "error": "no_shadow", "file": rel_file}
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(src.read_bytes())
    route_event("Bhairav", "Brhmaa", "shadow_rollback", {"file": rel_file})
    return {"ok": True, "file": rel_file, "restored": True}
