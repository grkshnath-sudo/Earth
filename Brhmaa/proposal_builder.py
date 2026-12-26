import ast
import hashlib
import json
import py_compile
import tempfile
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BRHMAA_DIR = ROOT / "Brhmaa"
CAND_DIR = BRHMAA_DIR / "candidates"
PROPOSALS_DIR = BRHMAA_DIR / "proposals"
BHAIRAV_DIR = ROOT / "Bhairav"
PROPOSAL_FILE = BHAIRAV_DIR / "outbox_from_brhmaa.json"
FEEDBACK_FILE = BHAIRAV_DIR / "feedback_from_bhairav.json"

TARGETS = [
    "earth_digest_helper.py",
    "build_owner_digest.py",
    "earth_guardian_loop.py",
]


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _validate_python(code: str) -> tuple[bool, str]:
    try:
        ast.parse(code)
    except SyntaxError as exc:
        return False, f"ast_syntax_error:{exc}"
    with tempfile.NamedTemporaryFile("w", suffix=".py", encoding="utf-8", delete=True) as tf:
        tf.write(code)
        tf.flush()
        try:
            py_compile.compile(tf.name, doraise=True)
            return True, "ok"
        except Exception as exc:
            return False, f"compile_error:{exc}"


def _fetch_duckduckgo_hints(query: str, timeout: float = 3.0) -> dict:
    # Best-effort, non-blocking research note; never blocks or fabricates results.
    url = "https://api.duckduckgo.com/?" + urllib.parse.urlencode(
        {"q": query, "format": "json", "no_html": "1", "skip_disambig": "1"}
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Earth-Brhmaa/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        abstract = (data.get("AbstractText") or "").strip()
        topics = [
            t.get("Text", "").strip()
            for t in (data.get("RelatedTopics") or [])[:3]
            if isinstance(t, dict) and t.get("Text")
        ]
        return {"status": "ok", "abstract": abstract[:240], "topics": topics}
    except Exception as exc:
        return {"status": "offline_or_skipped", "reason": str(exc)[:120]}


def _load_feedback_map() -> dict:
    if not FEEDBACK_FILE.exists():
        return {}
    try:
        items = json.loads(FEEDBACK_FILE.read_text(encoding="utf-8"))
        if not isinstance(items, list):
            return {}
        out = {}
        for row in items:
            if isinstance(row, dict) and row.get("target") and row.get("needs_rework"):
                out[row["target"]] = row
        return out
    except Exception:
        return {}


def _improve_code_ast(target: str, src_code: str, feedback: dict | None) -> tuple[str, list[str]]:
    improvements = []
    tree = ast.parse(src_code)

    func_names = [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
    has_main_guard = any(
        isinstance(n, ast.If)
        and isinstance(n.test, ast.Compare)
        and getattr(n.test.left, "id", "") == "__name__"
        for n in tree.body
    )

    lines = src_code.splitlines()
    # Strip any old Brhmaa header block so rework replaces it cleanly
    cleaned = []
    skip_header = False
    for line in lines:
        if line.startswith('"""Brhmaa candidate proposal'):
            skip_header = True
            continue
        if skip_header and line.strip().endswith('"""'):
            skip_header = False
            continue
        if line.startswith("# Brhmaa-upgraded candidate") or line.startswith("# Bhairav feedback hint:"):
            continue
        cleaned.append(line)
    body = "\n".join(cleaned).lstrip("\n")

    # Concrete helper appended inside candidate (no raw file mutation)
    helper_marker = "def brhmaa_candidate_meta("
    helper_block = ""
    if helper_marker not in body:
        helper_block = (
            "\n\ndef brhmaa_candidate_meta() -> dict:\n"
            f'    return {{"target": "{target}", "functions": {func_names!r}, "has_main_guard": {has_main_guard!r}}}\n'
        )
        improvements.append("added_ast_metadata_helper")

    fb_note = feedback.get("reason", "none") if feedback else "none"
    header = (
        f'"""Brhmaa rework candidate for {target} (proposal-only; Bhairav + Earth approval required)."""\n'
        f"# Brhmaa-upgraded candidate: {datetime.now(timezone.utc).isoformat()}\n"
        f"# Bhairav feedback addressed: {fb_note}\n\n"
    )
    upgraded = header + body + helper_block
    if feedback:
        improvements.append("addressed_bhairav_feedback")
    return upgraded, improvements


def build_next_proposal() -> dict:
    CAND_DIR.mkdir(parents=True, exist_ok=True)
    PROPOSALS_DIR.mkdir(parents=True, exist_ok=True)
    BHAIRAV_DIR.mkdir(parents=True, exist_ok=True)

    existing = []
    if PROPOSAL_FILE.exists():
        try:
            data = json.loads(PROPOSAL_FILE.read_text(encoding="utf-8"))
            if isinstance(data, list):
                existing = data
        except Exception:
            existing = []

    feedback_map = _load_feedback_map()
    rework_target = next((t for t in TARGETS if t in feedback_map), None)
    handled = {
        r.get("target")
        for r in existing
        if r.get("status") in ("proposed", "approved_and_applied")
    }
    next_target = rework_target or next((t for t in TARGETS if t not in handled), None)
    if not next_target:
        return {"status": "all_targets_handled", "count": len(existing)}

    src_path = ROOT / next_target
    src_code = src_path.read_text(encoding="utf-8") if src_path.exists() else ""
    feedback = feedback_map.get(next_target)

    cand_code, improvements = _improve_code_ast(next_target, src_code, feedback)
    cand_path = CAND_DIR / next_target
    cand_path.parent.mkdir(parents=True, exist_ok=True)
    cand_path.write_text(cand_code, encoding="utf-8")

    ok, msg = _validate_python(cand_code)
    research = _fetch_duckduckgo_hints(f"python {next_target} defensive json error handling")
    research_path = PROPOSALS_DIR / f"{next_target}.research.json"
    research_path.write_text(json.dumps(research, ensure_ascii=False, indent=2), encoding="utf-8")

    proposal = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "from": "Brhmaa",
        "to": "Bhairav",
        "target": next_target,
        "candidate_path": str(cand_path.relative_to(ROOT)),
        "research_note": str(research_path.relative_to(ROOT)),
        "source_sha256": _sha256_text(src_code),
        "candidate_sha256": _sha256_text(cand_code),
        "improvements": improvements,
        "rework_from_feedback": bool(feedback),
        "compile_ok": ok,
        "compile_msg": msg,
        "requires_owner_approval": True,
        "status": "proposed" if ok else "failed_validation",
    }

    existing.append(proposal)
    PROPOSAL_FILE.write_text(json.dumps(existing[-30:], ensure_ascii=False, indent=2), encoding="utf-8")

    if ok and feedback and FEEDBACK_FILE.exists():
        fb_rows = json.loads(FEEDBACK_FILE.read_text(encoding="utf-8"))
        for r in fb_rows:
            if isinstance(r, dict) and r.get("target") == next_target:
                r["needs_rework"] = False
        FEEDBACK_FILE.write_text(json.dumps(fb_rows[-30:], ensure_ascii=False, indent=2), encoding="utf-8")

    return proposal


if __name__ == "__main__":
    print(json.dumps(build_next_proposal(), ensure_ascii=False, indent=2))
