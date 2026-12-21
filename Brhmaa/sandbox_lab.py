import ast
import py_compile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_RETRIES = 3

def verify_python_syntax(rel_file: str) -> dict:
    p = ROOT / rel_file
    if not p.exists():
        return {"ok": False, "file": rel_file, "error": "missing"}
    if p.suffix != ".py":
        return {"ok": True, "file": rel_file, "note": "non-py"}
    try:
        ast.parse(p.read_text(encoding="utf-8", errors="ignore"))
        with tempfile.NamedTemporaryFile(suffix=".pyc", delete=True) as tmp:
            py_compile.compile(str(p), cfile=tmp.name, doraise=True)
        return {"ok": True, "file": rel_file, "sandbox": "ast_and_compile_ok"}
    except Exception as e:
        return {"ok": False, "file": rel_file, "error": f"{type(e).__name__}:{e}"}

def run_staged_with_retry(rel_file: str, staged_path: Path, retries: int = 0) -> dict:
    if retries >= MAX_RETRIES:
        return {"ok": False, "file": rel_file, "retries": retries, "action": "defer_naa"}
    if not staged_path.exists():
        return {"ok": False, "file": rel_file, "retries": retries + 1, "error": "missing_staged"}
    try:
        ast.parse(staged_path.read_text(encoding="utf-8", errors="ignore"))
        with tempfile.NamedTemporaryFile(suffix=".pyc", delete=True) as tmp:
            py_compile.compile(str(staged_path), cfile=tmp.name, doraise=True)
        return {"ok": True, "file": rel_file, "retries": retries, "sandbox": "staged_ok"}
    except Exception as e:
        nxt = retries + 1
        return {
            "ok": False,
            "file": rel_file,
            "retries": nxt,
            "error": f"{type(e).__name__}:{e}",
            "action": "defer_naa" if nxt >= MAX_RETRIES else "retry",
        }
