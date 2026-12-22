import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REGISTRY_FILE = ROOT / "Bhairav" / "modules_registry.json"

def load_approved_modules() -> dict:
    if not REGISTRY_FILE.exists():
        return {}
    data = json.loads(REGISTRY_FILE.read_text(encoding="utf-8"))
    return {k: v for k, v in data.get("modules", {}).items() if v.get("approved") and v.get("enabled")}

def call_module(name: str, func_name: str, *args, **kwargs):
    meta = load_approved_modules().get(name)
    if not meta:
        raise PermissionError(f"{name} approved nahi hai.")
    spec = importlib.util.spec_from_file_location(f"ext_{name}", ROOT / name / meta["entry"])
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return getattr(mod, func_name)(*args, **kwargs)
