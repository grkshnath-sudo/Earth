import hashlib, json, re, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE_DIR = ROOT / ".sync_state"
MANIFEST_FILE = STATE_DIR / "sync_manifest.json"
RECEIPT_FILE = STATE_DIR / "emergency_receipt.json"

LOCAL_ONLY_EXACT = {".env", ".gitignore", ".tg_offset"}
LOCAL_ONLY_PREFIXES = (".backups/", ".sync_state/", "__pycache__/", ".git/")
BRAIN_NAMES = {
    "earth_memory.json", "earth_roster.json", "earth_characters.json",
    "owner_digest.json", "earth_memory.json",
}
BRAIN_DIRS = ("Sunil_Owner/",)
SECRET_PATTERNS = [
    re.compile(r"github_pat_[A-Za-z0-9_]+"),
    re.compile(r"gsk_[A-Za-z0-9_]+"),
    re.compile(r"sk-or-v1-[A-Za-z0-9]+"),
    re.compile(r"postgres(?:ql)?://[^\s\"']+"),
    re.compile(r"\b\d{8,}:[A-Za-z0-9_-]{20,}\b"),
]

def _load(p: Path, default):
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default

def _save(p: Path, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def scan_secrets(path: Path) -> list[str]:
    if not path.is_file() or path.stat().st_size > 1_500_000:
        return []
    txt = path.read_text(encoding="utf-8", errors="ignore")
    return [pat.pattern for pat in SECRET_PATTERNS if pat.search(txt)]

def build_manifest() -> dict:
    existing = _load(MANIFEST_FILE, {"items": {}}).get("items", {})
    items = {}
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT).as_posix()
        if rel in LOCAL_ONLY_EXACT or rel.startswith(LOCAL_ONLY_PREFIXES) or rel.endswith((".pyc", ".bak")):
            dest = "local_only"
        elif rel in existing:
            dest = existing[rel].get("destination", "git")
        elif rel.startswith(BRAIN_DIRS) or p.name in BRAIN_NAMES:
            dest = "both"
        else:
            dest = "git"
        secrets = scan_secrets(p) if dest != "local_only" else []
        digest = hashlib.sha256(p.read_bytes()).hexdigest()[:16]
        items[rel] = {
            "destination": dest,
            "sha256_16": digest,
            "blocked_secret": bool(secrets),
            "secret_rules": secrets,
        }
    manifest = {"updated_at": int(time.time()), "items": items}
    _save(MANIFEST_FILE, manifest)
    return manifest

def detect_emergency() -> list[str]:
    reasons = []
    for fname in ("TOKEN_ALERT.txt", "BHUTNATH_ALERT.txt"):
        if (ROOT / fname).exists():
            reasons.append(f"alert_file:{fname}")
    alerts_p = ROOT / "Bhairav" / "memory_alerts.json"
    alerts = _load(alerts_p, [])
    if alerts and int(time.time()) - int(alerts[-1].get("ts", 0)) < 900:
        reasons.append("recent_memory_isolation_alert")
    for core in ("Earth_main.py", "Bhairav/guard_router.py"):
        if not (ROOT / core).exists():
            reasons.append(f"missing_core:{core}")
    return reasons

def summary() -> dict:
    m = build_manifest()
    counts = {"git": 0, "cloud_brain": 0, "both": 0, "local_only": 0, "blocked_secrets": []}
    for rel, info in m["items"].items():
        counts[info["destination"]] = counts.get(info["destination"], 0) + 1
        if info["blocked_secret"]:
            counts["blocked_secrets"].append(rel)
    counts["emergencies"] = detect_emergency()
    return counts

if __name__ == "__main__":
    print(json.dumps(summary(), indent=2, ensure_ascii=False))
