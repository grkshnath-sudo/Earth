"""Brhmaa rework candidate for earth_digest_helper.py (proposal-only; Bhairav + Earth approval required)."""
# Brhmaa-upgraded candidate: 2026-12-26T07:07:33.235058+00:00
# Bhairav feedback addressed: needs_real_upgrade_not_header_copy

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIGEST_FILE = ROOT / "owner_digest.json"
GUARD_STATE = ROOT / "earth_guardian_state.json"
ALERT_QUEUE = ROOT / "Bhairav" / "telegram_alert_queue.json"


def read_earth_pulse() -> dict:
    digest = {}
    guard = {}
    alerts = []
    if DIGEST_FILE.exists():
        try:
            digest = json.loads(DIGEST_FILE.read_text(encoding="utf-8"))
        except Exception:
            digest = {}
    if GUARD_STATE.exists():
        try:
            guard = json.loads(GUARD_STATE.read_text(encoding="utf-8"))
        except Exception:
            guard = {}
    if ALERT_QUEUE.exists():
        try:
            alerts = json.loads(ALERT_QUEUE.read_text(encoding="utf-8"))
        except Exception:
            alerts = []

    state = digest.get("state", {})
    pending = state.get("what_is_pending", [])
    return {
        "digest_ts": digest.get("generated_at", "none"),
        "guardian_last_run": guard.get("last_run", "none"),
        "issues": guard.get("issues", []),
        "quarantined_candidates": guard.get("quarantined_candidates", 0),
        "pending_count": len(pending) if isinstance(pending, list) else 0,
        "next_step": state.get("next_step", ""),
        "pending_alerts": len(alerts) if isinstance(alerts, list) else 0,
    }


def format_earth_status_line() -> str:
    p = read_earth_pulse()
    issue_txt = "koi dikkat nahi" if not p["issues"] else ", ".join(p["issues"])
    return (
        f"Earth pulse: {issue_txt} | pending projects: {p['pending_count']} | "
        f"quarantined candidates: {p['quarantined_candidates']} | "
        f"alerts: {p['pending_alerts']} | next: {p['next_step']}"
    )

def brhmaa_candidate_meta() -> dict:
    return {"target": "earth_digest_helper.py", "functions": ['read_earth_pulse', 'format_earth_status_line'], "has_main_guard": False}
