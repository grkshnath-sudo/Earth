import hashlib, json, os, sys, time, urllib.request
from pathlib import Path
try:
    from Sync_Vault.sync_guard import build_manifest, detect_emergency
except ImportError:
    from sync_guard import build_manifest, detect_emergency

ROOT = Path(__file__).resolve().parents[1]
STATE_FILE = ROOT / ".sync_state" / "brain_sync_state.json"

def _load_env():
    env_p = ROOT / ".env"
    if not env_p.exists():
        return
    for line in env_p.read_text(encoding="utf-8", errors="ignore").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())

def collect_brain_bundle() -> dict:
    manifest = build_manifest()
    bundle = {"ts": int(time.time()), "files": {}, "log_highlights": []}
    for rel, info in manifest["items"].items():
        if info["destination"] in ("cloud_brain", "both") and not info["blocked_secret"]:
            p = ROOT / rel
            if p.exists():
                bundle["files"][rel] = p.read_text(encoding="utf-8", errors="ignore")[:200_000]
    bus = ROOT / "Bhairav" / "bus_events.json"
    if bus.exists():
        try:
            evs = json.loads(bus.read_text(encoding="utf-8"))
            bundle["log_highlights"] = evs[-20:] if isinstance(evs, list) else []
        except Exception:
            pass
    raw = json.dumps(bundle, ensure_ascii=False, sort_keys=True).encode("utf-8")
    bundle["checksum"] = hashlib.sha256(raw).hexdigest()
    return bundle

def push_upstash(bundle: dict) -> dict:
    _load_env()
    url = os.environ.get("UPSTASH_VECTOR_REST_URL", "").rstrip("/")
    tok = os.environ.get("UPSTASH_VECTOR_REST_TOKEN", "")
    if not url or not tok:
        return {"ok": False, "reason": "missing_upstash_env"}
    payload = {
        "id": "earth-brain-latest",
        "vector": [0.0] * 8,
        "metadata": {
            "ts": bundle["ts"],
            "checksum": bundle["checksum"],
            "file_count": len(bundle["files"]),
            "snapshot": json.dumps(bundle, ensure_ascii=False)[:35_000],
        },
    }
    req = urllib.request.Request(
        f"{url}/upsert",
        data=json.dumps([payload]).encode("utf-8"),
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return {"ok": True, "status": r.status}
    except Exception as e:
        return {"ok": False, "error": str(e)[:200]}

def push_neon(bundle: dict) -> dict:
    _load_env()
    dsn = os.environ.get("DATABASE_URL_POOLED") or os.environ.get("DATABASE_URL")
    if not dsn:
        return {"ok": False, "reason": "missing_database_url"}
    try:
        import psycopg
        with psycopg.connect(dsn, autocommit=True) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS earth_brain_snapshots (
                    id TEXT PRIMARY KEY,
                    ts BIGINT NOT NULL,
                    checksum TEXT NOT NULL,
                    payload JSONB NOT NULL
                )
            """)
            conn.execute("""
                INSERT INTO earth_brain_snapshots (id, ts, checksum, payload)
                VALUES ('latest', %s, %s, %s::jsonb)
                ON CONFLICT (id) DO UPDATE SET ts=EXCLUDED.ts, checksum=EXCLUDED.checksum, payload=EXCLUDED.payload
            """, (bundle["ts"], bundle["checksum"], json.dumps(bundle, ensure_ascii=False)))
        return {"ok": True, "driver": "psycopg"}
    except Exception as e:
        return {"ok": False, "error": str(e)[:200]}

def sync_all(emergency: bool = False) -> dict:
    bundle = collect_brain_bundle()
    neon = push_neon(bundle)
    upstash = push_upstash(bundle)
    state = {
        "ts": bundle["ts"],
        "checksum": bundle["checksum"],
        "emergency": emergency,
        "reasons": detect_emergency() if emergency else [],
        "neon": neon,
        "upstash": upstash,
    }
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    return state

def fetch_earth_memory_with_failover() -> dict:
    _load_env()
    dsn = os.environ.get("DATABASE_URL_POOLED") or os.environ.get("DATABASE_URL")
    if dsn:
        try:
            import psycopg
            with psycopg.connect(dsn) as conn:
                row = conn.execute("SELECT payload FROM earth_brain_snapshots WHERE id='latest'").fetchone()
                if row:
                    files = row[0].get("files", {})
                    return {"source": "neon", "earth_memory": files.get("earth_memory.json", "{}")}
        except Exception:
            pass
    url = os.environ.get("UPSTASH_VECTOR_REST_URL", "").rstrip("/")
    tok = os.environ.get("UPSTASH_VECTOR_REST_TOKEN", "")
    if url and tok:
        try:
            req = urllib.request.Request(
                f"{url}/fetch",
                data=json.dumps({"ids": ["earth-brain-latest"], "includeMetadata": True}).encode("utf-8"),
                headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=15) as r:
                data = json.loads(r.read().decode("utf-8"))
                meta = (data.get("result") or [{}])[0].get("metadata", {})
                snap = json.loads(meta.get("snapshot", "{}"))
                return {"source": "upstash", "earth_memory": snap.get("files", {}).get("earth_memory.json", "{}")}
        except Exception:
            pass
    local_p = ROOT / "earth_memory.json"
    return {"source": "local", "earth_memory": local_p.read_text(encoding="utf-8") if local_p.exists() else "{}"}

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "dry"
    if cmd == "sync":
        print(json.dumps(sync_all(emergency="--emergency" in sys.argv), indent=2))
    elif cmd in ("earth", "payal"):
        print(json.dumps(fetch_earth_memory_with_failover(), indent=2))
    else:
        b = collect_brain_bundle()
        print(json.dumps({"files": list(b["files"].keys()), "checksum": b["checksum"]}, indent=2))
