import ast, json, time
from pathlib import Path

def evaluate_candidate(orig_path: Path, cand_path: Path, report_path: Path) -> dict:
    reasons = []
    compile_ok = False
    cand_metrics = {}
    orig_metrics = {}
    try:
        src = cand_path.read_text(encoding="utf-8", errors="replace")
        compile(src, str(cand_path), "exec")
        tree = ast.parse(src)
        compile_ok = True
        lines = [l for l in src.splitlines() if l.strip() and not l.strip().startswith("#")]
        funcs = sum(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) for n in ast.walk(tree))
        cand_metrics = {"bytes": cand_path.stat().st_size, "code_lines": len(lines), "funcs": funcs}
    except Exception as e:
        reasons.append(f"compile_or_ast_fail: {e}")

    if orig_path.exists():
        try:
            osrc = orig_path.read_text(encoding="utf-8", errors="replace")
            otree = ast.parse(osrc)
            olines = [l for l in osrc.splitlines() if l.strip() and not l.strip().startswith("#")]
            ofuncs = sum(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) for n in ast.walk(otree))
            orig_metrics = {"bytes": orig_path.stat().st_size, "code_lines": len(olines), "funcs": ofuncs}
        except Exception as e:
            reasons.append(f"orig_parse_warn: {e}")

    better = False
    if compile_ok and orig_metrics:
        if cand_metrics["funcs"] >= orig_metrics["funcs"] and cand_metrics["code_lines"] <= int(orig_metrics["code_lines"] * 1.35 + 10):
            better = True
        else:
            if cand_metrics["funcs"] < orig_metrics["funcs"]:
                reasons.append("fewer_functions_than_orig")
            if cand_metrics["code_lines"] > int(orig_metrics["code_lines"] * 1.35 + 10):
                reasons.append("code_bloated_vs_orig")
    elif compile_ok:
        better = True

    report = {
        "ts": int(time.time()),
        "file": "Bhairav/guard_router.py",
        "compile_ok": compile_ok,
        "better_than_old": better,
        "install_allowed": bool(compile_ok and better),
        "orig": orig_metrics,
        "candidate": cand_metrics,
        "reasons": reasons,
    }
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report
