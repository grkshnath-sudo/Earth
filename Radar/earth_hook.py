import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def validate_manifest(folder_name: str) -> tuple[bool, str]:
    mf = ROOT / folder_name / "manifest.json"
    if not mf.exists():
        return False, "manifest.json missing"
    try:
        data = json.loads(mf.read_text(encoding="utf-8"))
    except Exception as e:
        return False, f"manifest invalid json: {e}"
    for req in ("name", "entry", "callable"):
        if not data.get(req):
            return False, f"manifest missing {req}"
    if not (ROOT / folder_name / data["entry"]).exists():
        return False, f"entry missing: {data['entry']}"
    if data.get("enabled") is False:
        return False, "disabled in manifest"
    return True, "ok"

def real_runtime_truth() -> str:
    try:
        ps = subprocess.check_output(["ps", "-ef"], text=True, errors="ignore")
        postman_up = "telegram_postman.py" in ps
        worker_up = "brahma_worker" in ps
    except Exception:
        postman_up, worker_up = False, False
    reg_file = ROOT / "Bhairav" / "modules_registry.json"
    mods = []
    if reg_file.exists():
        try:
            mods = list(json.loads(reg_file.read_text(encoding="utf-8")).get("modules", {}).keys())
        except Exception:
            mods = []
    ok_r, reason_r = validate_manifest("Radar")
    return (
        f"Sach check: postman={'ON' if postman_up else 'OFF'}, "
        f"brahma_worker={'ON' if worker_up else 'OFF'}, "
        f"registry={mods}, Radar_manifest={'OK' if ok_r else reason_r}."
    )

def maybe_handle_on_demand(user_text: str, bhairav_state_text: str = "") -> str | None:
    low = (user_text or "").lower()
    if any(k in low for k in ("status", "brhmaa", "bhairav", "background", "sach")) and any(
        w in low for w in ("kya kar", "chal raha", "live", "sach", "status")
    ):
        return (real_runtime_truth() + " " + bhairav_state_text).strip()
    triggers = ("news", "khabar", "rashifal", "modi", "pmo", "research", "wiki", "tweet", "x ", "summary", "saar", "ahilyanagar", "nagar")
    if not any(t in low for t in triggers):
        return None
    ok, reason = validate_manifest("Radar")
    if not ok:
        return f"Radar active nahi hai ({reason}). Pehle Radar/manifest.json sahi karein."
    try:
        from Radar.loader import call_module
        from Radar.radar_client import smart_handle_request; return smart_handle_request(user_text)
    except Exception as e:
        return f"Radar call ruk gaya: {e}"
