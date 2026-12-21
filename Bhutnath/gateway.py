from Bhutnath.scheduler import run_scout_if_due
from Bhutnath.fallback_engine import run_with_fallback

def detect_category(prompt: str, task: str = "auto") -> str:
    if task in ("chat", "coding", "thinking"):
        return task
    s = (prompt or "").lower()
    if any(w in s for w in ("code", "python", "js", "sql", "bug", "error", "api", "html", "css", "script", "traceback")):
        return "coding"
    if any(w in s for w in ("prove", "math", "reason", "compare", "strategy", "architecture", "think")):
        return "thinking"
    return "chat"

def ask(prompt: str, task: str = "auto", caller: str = "", sync_scout: bool = False) -> str:
    if sync_scout:
        run_scout_if_due(force=True)
    cat = detect_category(prompt, task)
    return run_with_fallback(cat, prompt, caller=caller)
