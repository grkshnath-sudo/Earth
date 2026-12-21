import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

def prepare_study_brief(topic: str, praneel_brief: dict | None = None) -> dict:
    note = {
        "mode": "idle_learning_no_approval_wait",
        "topic": topic,
        "source": "Praneel (free/no-key mode; LLM only when needed)",
        "research": (praneel_brief or {}).get("summary", "Pending Praneel sync."),
    }
    (HERE / "last_study_brief.json").write_text(json.dumps(note, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return note
