"""Brhmaa rework candidate for build_owner_digest.py (proposal-only; Bhairav + Earth approval required)."""
# Brhmaa-upgraded candidate: 2026-12-26T07:11:15.442088+00:00
# Bhairav feedback addressed: none

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OWNER_DIR = ROOT / "Sunil_Owner"
MEM_FILE = ROOT / "earth_memory.json"
OUT_FILE = ROOT / "owner_digest.json"
BHAIRAV_OUTBOX = ROOT / "Bhairav" / "outbox_from_earth.json"

OWNER_6 = [
    "Sunil_profile.json",
    "Sunil_Soul_and_Mindset.json",
    "Active_Projects_and_Plans.json",
    "Daily_Routines_and_Workflows.json",
    "Technical_and_Personal_Interests.json",
    "Vision_and_Philosophy.json",
]

ESCAPED_U_RE = re.compile(r"\\u[0-9a-fA-F]{4}")


def decode_escaped_strings(obj):
    if isinstance(obj, dict):
        return {k: decode_escaped_strings(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [decode_escaped_strings(v) for v in obj]
    if isinstance(obj, str) and ESCAPED_U_RE.search(obj):
        try:
            return obj.encode("utf-8").decode("unicode_escape")
        except Exception:
            return obj
    return obj


def load_json_safe(path: Path, default):
    if not path.exists():
        return default
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return decode_escaped_strings(raw)
    except Exception as exc:
        return {"_error": str(exc), "_path": str(path)}


def build_digest() -> dict:
    owner_objects = {}
    checksum_parts = []

    for name in OWNER_6:
        data = load_json_safe(OWNER_DIR / name, {})
        owner_objects[name] = data
        checksum_parts.append(json.dumps(data, ensure_ascii=False, sort_keys=True))

    mem = load_json_safe(
        MEM_FILE,
        {"owner": "Sunil", "identity": "Earth", "facts": {}, "turns": [], "corrections": []},
    )

    projects_doc = owner_objects.get("Active_Projects_and_Plans.json", {})
    active_projects = projects_doc.get("active_operational_projects", [])
    pending_items = [
        f"{p.get('project_id', 'PRJ')}: {p.get('name', 'unnamed')}"
        for p in active_projects
        if isinstance(p, dict)
    ]

    bhairav_status = "ready"
    if BHAIRAV_OUTBOX.exists():
        bhairav_status = "directive_queued"

    digest = {
        "schema_version": "2.1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_checksum": hashlib.sha256("\n".join(checksum_parts).encode("utf-8")).hexdigest()[:16],
        "persona": {
            "name": "Earth",
            "mode": "executive_power_not_filenames",
            "bhairav_role": "project_protector_and_gate",
            "brhmaa_role": "proposal_only_until_bhairav_approval",
            "local_llm_budget_ratio": 0.0005,
        },
        "owner_context": owner_objects,
        "state": {
            "what_happened": [
                "6 Sunil_Owner files decoded into clean objects.",
                f"Bhairav handoff status: {bhairav_status}.",
                f"Memory turns count: {len(mem.get('turns', [])) if isinstance(mem, dict) else 0}.",
            ],
            "what_is_pending": pending_items
            or ["Isolate Brhmaa/candidates from runtime imports and verify Telegram alert gate."],
            "next_step": "Run background guardian check (Earth -> Bhairav -> Brhmaa proposal check) and alert Telegram only on approval/error.",
        },
    }

    OUT_FILE.write_text(json.dumps(digest, ensure_ascii=False, indent=2), encoding="utf-8")
    return digest


if __name__ == "__main__":
    d = build_digest()
    print("DIGEST_OK:", OUT_FILE, "checksum=", d["source_checksum"], "next=", d["state"]["next_step"])

def brhmaa_candidate_meta() -> dict:
    return {"target": "build_owner_digest.py", "functions": ['decode_escaped_strings', 'load_json_safe', 'build_digest'], "has_main_guard": True}
