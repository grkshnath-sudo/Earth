import json, os, subprocess, sys, time
from pathlib import Path
try:
    from Sync_Vault.sync_guard import build_manifest, detect_emergency
except ImportError:
    from sync_guard import build_manifest, detect_emergency

ROOT = Path(__file__).resolve().parents[1]

def _load_env():
    env_p = ROOT / ".env"
    if not env_p.exists():
        return
    for line in env_p.read_text(encoding="utf-8", errors="ignore").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())

def _run(args: list[str]) -> tuple[int, str]:
    p = subprocess.run(args, cwd=ROOT, text=True, capture_output=True)
    return p.returncode, (p.stdout + p.stderr).strip()

def ensure_gitignore():
    gi = ROOT / ".gitignore"
    required = [".env", ".backups/", ".sync_state/", "__pycache__/", "*.pyc", "*.bak", ".tg_offset", "Sunil_Owner/", "earth_memory.json"]
    current = gi.read_text(encoding="utf-8", errors="ignore").splitlines() if gi.exists() else []
    merged = list(current)
    for r in required:
        if r not in merged:
            merged.append(r)
    gi.write_text("\n".join(merged).rstrip() + "\n", encoding="utf-8")

def _authed_remote() -> str:
    _load_env()
    url = os.environ.get("GITHUB_REPO_URL", "").strip()
    tok = os.environ.get("GITHUB_TOKEN", "").strip()
    if url.startswith("https://") and tok:
        return url.replace("https://", f"https://x-access-token:{tok}@", 1)
    return url

def push(emergency: bool = False) -> dict:
    ensure_gitignore()
    manifest = build_manifest()
    blocked = [k for k, v in manifest["items"].items() if v["blocked_secret"]]
    if blocked:
        return {"ok": False, "blocked_secrets": blocked}
    branch = f"emergency/backup-{int(time.time())}" if emergency else "main"
    if emergency:
        _run(["git", "checkout", "-B", branch])
    _run(["git", "add", "-A"])
    _run(["git", "reset", "--", ".env", ".sync_state", ".backups", "Sunil_Owner", "earth_memory.json"])
    rc, out = _run(["git", "commit", "-m", f"{'emergency ' if emergency else ''}earth sync {int(time.time())}"])
    remote = _authed_remote()
    if not remote:
        return {"ok": False, "reason": "missing_github_remote", "commit": out}
    prc, pout = _run(["git", "push", remote, f"HEAD:refs/heads/{branch}"])
    return {"ok": prc == 0, "branch": branch, "commit": out, "push": pout}

def pull() -> dict:
    remote = _authed_remote()
    if not remote:
        return {"ok": False, "reason": "missing_github_remote"}
    rc, out = _run(["git", "pull", remote, "main"])
    return {"ok": rc == 0, "output": out}

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "push":
        print(json.dumps(push(emergency="--emergency" in sys.argv), indent=2))
    elif cmd == "pull":
        print(json.dumps(pull(), indent=2))
    elif cmd == "emergency":
        reasons = detect_emergency()
        print(json.dumps({"reasons": reasons, "result": push(emergency=True) if reasons else "no_emergency"}, indent=2))
    else:
        ensure_gitignore()
        rc, out = _run(["git", "status", "--short"])
        print(out or "clean")
