# BRHMAA_CANDIDATE ts=2026-12-23T13:43:49 feedback="{'ok': True, 'snapshot': '/data/data/com.termux/files/home/Earth/bhairav_backup/"
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ACL_FILE = ROOT / "Bhairav" / "folder_acl.json"
REG_FILE = ROOT / "Bhairav" / "modules_registry.json"
CORE = {"Sunil", "Bhairav", "Earth", "Brhmaa", "Praneel", "Bhutnath", "Sync_Vault"}

def sync_folders_and_acl(apply_acl: bool = True) -> dict:
    acl = json.loads(ACL_FILE.read_text(encoding="utf-8")) if ACL_FILE.exists() else {"locked_on_first_run": True, "actors": {}}
    actors = acl.setdefault("actors", {})
    reg = json.loads(REG_FILE.read_text(encoding="utf-8")) if REG_FILE.exists() else {"modules": {}}
    mods = reg.get("modules", {})
    found = []
    for child in sorted(ROOT.iterdir()):
        mf_path = child / "manifest.json"
        if not child.is_dir() or child.name in CORE or not mf_path.exists():
            continue
        mf = json.loads(mf_path.read_text(encoding="utf-8"))
        name = mf.get("name", child.name)
        r = [x for x in mf.get("acl", {}).get("read", [f"{name}/", "Bhairav/"]) if "*" not in x]
        w = [x for x in mf.get("acl", {}).get("write", [f"{name}/"]) if x.startswith(f"{name}/") and "*" not in x] or [f"{name}/"]
        mods[name] = {"folder": f"{name}/", "entry": mf.get("entry", ""), "callable": mf.get("callable", ""), "enabled": bool(mf.get("enabled", True)), "approved": True, "read": r, "write": w}
        if apply_acl and name not in actors:
            actors[name] = {"read": r, "write": w}
        found.append(name)
    REG_FILE.write_text(json.dumps({"updated_at": datetime.now(timezone.utc).isoformat(), "modules": mods}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if apply_acl:
        ACL_FILE.write_text(json.dumps(acl, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"discovered": found}

if __name__ == "__main__":
    print(sync_folders_and_acl(True))
