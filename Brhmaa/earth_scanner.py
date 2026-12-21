import ast, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {"__pycache__", ".git", "Brhmaa", "Praneel", "Bhairav"}

def scan_earth() -> dict:
    nodes, edges = {}, []
    for p in sorted(ROOT.rglob("*")):
        if any(part in SKIP_DIRS or part.startswith(".") for part in p.parts):
            continue
        if not p.is_file():
            continue
        rel = str(p.relative_to(ROOT))
        info = {"type": p.suffix or "file", "size": p.stat().st_size, "imports": []}
        if p.suffix == ".py":
            try:
                tree = ast.parse(p.read_text(encoding="utf-8", errors="ignore"))
                imps = []
                for n in ast.walk(tree):
                    if isinstance(n, ast.Import):
                        imps.extend(a.name for a in n.names)
                    elif isinstance(n, ast.ImportFrom) and n.module:
                        imps.append(n.module)
                info["imports"] = sorted(set(imps))
                for imp in info["imports"]:
                    edges.append({"from": rel, "to": imp})
            except Exception as e:
                info["parse_error"] = str(e)
        nodes[rel] = info
    return {"root": "Earth", "node_count": len(nodes), "nodes": nodes, "edges": edges}

def save_graph(out_path: Path | None = None) -> dict:
    target = out_path or (Path(__file__).resolve().parent / "world_graph.json")
    data = json.loads(target.read_text(encoding="utf-8")) if target.exists() else {}
    graph = scan_earth()
    data.update(graph)
    data.setdefault("targets", {"t1_map": True, "t2_all_files": False, "t3_kismat_locked": True})
    data["targets"]["t1_map"] = True
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return data
