import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BHAIRAV_DIR = ROOT / "Bhairav"
BACKUP_REQ = BHAIRAV_DIR / "backup_request_from_earth.json"


def compact_prompt_for_llm(text: str, max_words: int = 24) -> str:
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    words = cleaned.split(" ")
    return " ".join(words[:max_words])


def request_backup_via_bhairav(reason: str = "owner_requested_backup") -> dict:
    BHAIRAV_DIR.mkdir(parents=True, exist_ok=True)
    req = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "from": "Earth",
        "to": "Bhairav",
        "delegate_worker": "Sync_Vault",
        "action": "backup_snapshot",
        "reason": compact_prompt_for_llm(reason, 16),
        "requires_guard_check": True,
    }
    BACKUP_REQ.write_text(json.dumps(req, ensure_ascii=False, indent=2), encoding="utf-8")
    return req


if __name__ == "__main__":
    print(json.dumps(request_backup_via_bhairav("backup lo"), ensure_ascii=False, indent=2))
