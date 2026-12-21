import json
from pathlib import Path

OWNER_DIR = Path(__file__).resolve().parents[1] / "Sunil_Owner"
SIX_FILES = [
    "Active_Projects_and_Plans.json",
    "Daily_Routines_and_Workflows.json",
    "Sunil_Soul_and_Mindset.json",
    "Sunil_profile.json",
    "Technical_and_Personal_Interests.json",
    "Vision_and_Philosophy.json",
]

def read_six_files_summary() -> dict:
    found, missing = [], []
    for name in SIX_FILES:
        p = OWNER_DIR / name
        if p.exists():
            found.append(name)
        else:
            missing.append(name)
    mem_p = Path(__file__).resolve().parents[1] / "payal_memory.json"
    mem_ok = mem_p.exists()
    return {"found_6": found, "missing_6": missing, "payal_memory_present": mem_ok}
