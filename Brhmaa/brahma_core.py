import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Brhmaa.earth_scanner import save_graph
from Brhmaa.proposal_engine import apply_decision, make_proposal, pick_one_file
from Brhmaa.sandbox_lab import verify_python_syntax
from Brhmaa.study_guide import prepare_study_brief
from Brhmaa.handoff_bhairav import send_khushi_alert, send_proposal_to_bhairav
from Praneel.praneel_core import build_alignment_brief

HERE = Path(__file__).resolve().parent
MEM_FILE = HERE / "brahma_memory.json"

def _load_mem() -> dict:
    return json.loads(MEM_FILE.read_text(encoding="utf-8")) if MEM_FILE.exists() else {"cycles": 0, "completed_files": [], "khushi_alerts": []}

def _save_mem(m: dict) -> None:
    MEM_FILE.write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def build_blueprint() -> dict:
    graph = save_graph()
    target = pick_one_file(graph)
    brief = build_alignment_brief(topic=target or "Earth architecture")
    prepare_study_brief(target or "Earth", brief)
    return {"graph_nodes": graph["node_count"], "next_target": target, "kismat_locked": True}

def queue_proposal() -> dict:
    bp = build_blueprint()
    target = bp["next_target"]
    if not target:
        return {"status": "all_done", **bp}
    brief = build_alignment_brief(topic=target)
    prop = make_proposal(target, "1-file improvement proposal", brief.get("summary", ""))
    send_proposal_to_bhairav(prop)
    mem = _load_mem()
    mem["last_proposal"] = prop
    _save_mem(mem)
    return {"status": "queued_for_bhairav", "proposal": prop}

def record_approval(file_rel: str, decision: str) -> dict:
    q = apply_decision(file_rel, decision)
    if decision.strip().lower() in ("haan", "ha", "yes", "ok", "y"):
        chk = verify_python_syntax(file_rel)
        if chk.get("ok"):
            send_khushi_alert(file_rel, chk)
            mem = _load_mem()
            mem["cycles"] = mem.get("cycles", 0) + 1
            if file_rel not in mem["completed_files"]:
                mem["completed_files"].append(file_rel)
            mem["khushi_alerts"].append({"file": file_rel, "ok": True})
            _save_mem(mem)
            return {"status": "completed_khushi", "sandbox": chk, "queue": q}
    return {"status": "updated_queue", "queue": q}

def status() -> dict:
    return {"memory": _load_mem(), "blueprint_ready": True, "runtime_started": False}

if __name__ == "__main__":
    print(json.dumps(build_blueprint(), ensure_ascii=False, indent=2))
