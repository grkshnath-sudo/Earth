import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "Brhmaa" / "proposals" / "app_blueprints"
BHAIRAV_OUTBOX = ROOT / "Bhairav" / "outbox_from_brhmaa.json"

TEMPLATES = {
    "ride_hailing": {
        "name": "Ride-Hailing Blueprint (Ola/Uber/Rapido style)",
        "modules": ["auth_otp", "geo_matching", "fare_estimator", "trip_state_machine", "sos_audit"],
        "safety_gates": ["no_raw_secrets_in_repo", "rate_limit_dispatch", "owner_approval_for_payments"],
    },
    "chat_app": {
        "name": "Messaging / Chat Blueprint",
        "modules": ["identity_keys", "message_queue", "media_thumb_pipeline", "delivery_receipts", "abuse_filter"],
        "safety_gates": ["pii_redaction", "webhook_signature_check", "spam_backoff"],
    },
}


def build_blueprint(kind: str, prompt_note: str) -> dict:
    kind = kind if kind in TEMPLATES else "ride_hailing"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    spec = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "from": "Brhmaa",
        "to": "Bhairav",
        "kind": kind,
        "owner_note": (prompt_note or "").strip()[:160],
        "proposal_only": True,
        "requires_owner_approval": True,
        **TEMPLATES[kind],
    }
    out_file = OUT_DIR / f"{kind}_blueprint.json"
    out_file.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")

    items = []
    if BHAIRAV_OUTBOX.exists():
        try:
            data = json.loads(BHAIRAV_OUTBOX.read_text(encoding="utf-8"))
            if isinstance(data, list):
                items = data
        except Exception:
            items = []
    items.append({
        "ts": spec["ts"],
        "from": "Brhmaa",
        "to": "Bhairav",
        "target": str(out_file.relative_to(ROOT)),
        "kind": "app_blueprint",
        "requires_owner_approval": True,
        "status": "proposed",
    })
    BHAIRAV_OUTBOX.write_text(json.dumps(items[-30:], ensure_ascii=False, indent=2), encoding="utf-8")
    return {"saved": str(out_file.relative_to(ROOT)), "spec": spec}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", choices=["ride_hailing", "chat_app"], default="ride_hailing")
    ap.add_argument("--note", default="safe starter blueprint")
    args = ap.parse_args()
    print(json.dumps(build_blueprint(args.kind, args.note), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
