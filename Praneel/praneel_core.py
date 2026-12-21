import json
from pathlib import Path

from Praneel.jarvis_reality import jarvis_feasibility_note
from Praneel.owner_reader import read_six_files_summary
from Praneel.web_researcher import search_free_no_key

HERE = Path(__file__).resolve().parent
OUT_FILE = HERE / "alignment_brief.json"

def build_alignment_brief(topic: str = "Earth", use_llm: bool = False) -> dict:
    owner = read_six_files_summary()
    jarvis = jarvis_feasibility_note()
    web = search_free_no_key(f"{topic} python architecture", limit=2)
    questions_for_earth_main = []
    if owner["missing_6"]:
        questions_for_earth_main.append(f"Missing owner files: {', '.join(owner['missing_6'])}")
    brief = {
        "topic": topic,
        "summary": f"Owner files: {len(owner['found_6'])}/6; Jarvis scope: realistic automation.",
        "owner": owner,
        "jarvis": jarvis,
        "web_hooks": web,
        "send_to_earth_main": questions_for_earth_main,
        "llm_used": use_llm,
    }
    OUT_FILE.write_text(json.dumps(brief, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return brief
