import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT_DIR / ".env"
ALERT_PATH = ROOT_DIR / "TOKEN_ALERT.txt"

def load_env():
    env = dict(os.environ)
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env

def get_keys(provider: str):
    env = load_env()
    mapping = {"groq": "GROQ_API_KEY", "gemini": "GEMINI_API_KEY", "openrouter": "OPENROUTER_API_KEY", "telegram": "TELEGRAM_BOT_TOKEN"}
    raw = env.get(mapping.get(provider, ""), "")
    return [k.strip() for k in raw.split(",") if k.strip()]

def report_token_issue(provider: str, reason: str):
    existing = ALERT_PATH.read_text(encoding="utf-8") if ALERT_PATH.exists() else ""
    entry = f"[{provider.upper()}] {reason}\n"
    if entry not in existing:
        ALERT_PATH.write_text(existing + entry, encoding="utf-8")

def clear_token_alert(provider: str):
    if not ALERT_PATH.exists():
        return
    lines = [l for l in ALERT_PATH.read_text(encoding="utf-8").splitlines() if not l.startswith(f"[{provider.upper()}]")]
    ALERT_PATH.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
