import hashlib, json, os, sys, time, urllib.request
from pathlib import Path
from sync_guard import build_manifest, detect_emergency

ROOT = Path(__file__).resolve().parents[1]
STATE_FILE = ROOT / ".sync_state" / "brain_sync_state.json"

def _load_env():
    env_p = ROOT / ".env"
    if not env_p.exists():
        return
    for line in env_p.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

def collect_brain_bundle() -> dict:
    manifest = build_manifest()
    bundle = {"ts": int(time.time()), "files": {}, "log_highlights": []}
    for rel, info in manifest.get("items", {}).items():
        if info.get("destination") in ("cloud_brain", "both") and not info.get("blocked_secret"):
            p = ROOT / rel
            if p.exists() and p.is_file():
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

def _non_zero_vector(dim: int) -> list[float]:
    dim = max(1, int(dim))
    return [1.0] + [0.0] * (dim - 1)

def push_upstash(bundle: dict) -> dict:
    _load_env()
    url = os.environ.get("UPSTASH_VECTOR_REST_URL", "").rstrip("/")
    tok = os.environ.get("UPSTASH_VECTOR_REST_TOKEN", "")
    if not url or not tok:
        return {"ok": False, "reason": "missing_upstash_env"}
    dim = int(os.environ.get("UPSTASH_VECTOR_DIM", "768"))
    payload = [{
        "id": "earth-brain-latest",
        "vector": _non_zero_vector(dim),
        "metadata": {
            "ts": bundle["ts"],
            "checksum": bundle["checksum"],
            "file_count": len(bundle["files"]),
            "files_index": sorted(bundle["files"].keys())[:50],
        },
    }]
    req = urllib.request.Request(
        f"{url}/upsert",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            body = r.read().decode("utf-8", errors="ignore")[:200]
            return {"ok": True, "status": r.status, "dim": dim, "resp": body}
    except Exception as e:
        detail = ""
        if hasattr(e, "read"):
            try:
                detail = e.read().decode("utf-8", errors="ignore")[:200]
            except Exception:
                pass
        return {"ok": False, "dim": dim, "error": f"{str(e)[:160]} | {detail}"}

def _neon_http_endpoint(dsn: str) -> str:
    endpoint = os.environ.get("NEON_SQL_ENDPOINT", "").rstrip("/")
    if endpoint:
        return endpoint
    if "@" in dsn and "/" in dsn:
        host = dsn.split("@", 1)[1].split("/", 1)[0].split(":", 1)[0]
        if host.endswith(".neon.tech"):
            return f"https://{host}/sql"
    return ""

def _neon_http_exec(endpoint: str, dsn: str, query: str, params=None):
    body = {"query": query}
    if params is not None:
        body["params"] = params
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Neon-Connection-String": dsn},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.status, r.read().decode("utf-8", errors="ignore")[:250]

def push_neon(bundle: dict) -> dict:
    _load_env()
    dsn = os.environ.get("DATABASE_URL_POOLED") or os.environ.get("DATABASE_URL") or ""
    if not dsn:
        return {"ok": False, "reason": "missing_database_url"}
    payload_str = json.dumps(bundle, ensure_ascii=False)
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
                ON CONFLICT (id) DO UPDATE SET
                    ts = EXCLUDED.ts,
                    checksum = EXCLUDED.checksum,
                    payload = EXCLUDED.payload
            """, (bundle["ts"], bundle["checksum"], payload_str))
        return {"ok": True, "driver": "psycopg"}
    except ModuleNotFoundError:
        endpoint = _neon_http_endpoint(dsn)
        if not endpoint:
            return {"ok": False, "error": "psycopg_missing_and_no_neon_http_endpoint"}
        try:
            _neon_http_exec(endpoint, dsn, """
                CREATE TABLE IF NOT EXISTS earth_brain_snapshots (
                    id TEXT PRIMARY KEY,
                    ts BIGINT NOT NULL,
                    checksum TEXT NOT NULL,
                    payload JSONB NOT NULL
                )
            """)
            st, resp = _neon_http_exec(endpoint, dsn, """
                INSERT INTO earth_brain_snapshots (id, ts, checksum, payload)
                VALUES ('latest', $1, $2, $3::jsonb)
                ON CONFLICT (id) DO UPDATE SET
                    ts = EXCLUDED.ts,
                    checksum = EXCLUDED.checksum,
                    payload = EXCLUDED.payload
            """, [bundle["ts"], bundle["checksum"], payload_str])
            return {"ok": True, "driver": "neon_http_sql", "status": st, "resp": resp}
        except Exception as e:
            return {"ok": False, "driver": "neon_http_sql", "error": str(e)[:200]}
    except Exception as e:
        return {"ok": False, "driver": "psycopg", "error": str(e)[:200]}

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

def _parse_json_safe(raw, default):
    if isinstance(raw, dict):
        return raw
    if not isinstance(raw, str) or not raw.strip():
        return default
    try:
        return json.loads(raw)
    except Exception:
        return default

def fetch_earth_memory_with_failover() -> dict:
    _load_env()
    dsn = os.environ.get("DATABASE_URL_POOLED") or os.environ.get("DATABASE_URL") or ""
    if dsn:
        try:
            import psycopg
            with psycopg.connect(dsn) as conn:
                row = conn.execute("SELECT payload FROM earth_brain_snapshots WHERE id='latest'").fetchone()
                if row:
                    payload = _parse_json_safe(row[0], {})
                    files = payload.get("files", {}) if isinstance(payload, dict) else {}
                    if "earth_memory.json" in files:
                        return {"source": "neon_psycopg", "earth_memory": _parse_json_safe(files["earth_memory.json"], {})}
        except Exception:
            endpoint = _neon_http_endpoint(dsn)
            if endpoint:
                try:
                    _, resp = _neon_http_exec(
                        endpoint,
                        dsn,
                        "SELECT payload FROM earth_brain_snapshots WHERE id='latest'",
                    )
                    parsed = _parse_json_safe(resp, {})
                    rows = parsed.get("rows", []) if isinstance(parsed, dict) else []
                    if rows:
                        row0 = rows[0]
                        payload_raw = row0.get("payload") if isinstance(row0, dict) else row0[0]
                        payload = _parse_json_safe(payload_raw, {})
                        files = payload.get("files", {}) if isinstance(payload, dict) else {}
                        if "earth_memory.json" in files:
                            return {"source": "neon_http_sql", "earth_memory": _parse_json_safe(files["earth_memory.json"], {})}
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
                data = _parse_json_safe(r.read().decode("utf-8", errors="ignore"), {})
                res = data.get("result") or []
                meta = (res[0] or {}).get("metadata", {}) if res else {}
                snap = _parse_json_safe(meta.get("snapshot"), {})
                files = snap.get("files", {}) if isinstance(snap, dict) else {}
                if "earth_memory.json" in files:
                    return {"source": "upstash_meta", "earth_memory": _parse_json_safe(files["earth_memory.json"], {})}
        except Exception:
            pass

    local_p = ROOT / "earth_memory.json"
    local_data = _parse_json_safe(local_p.read_text(encoding="utf-8", errors="ignore") if local_p.exists() else "{}", {})
    return {"source": "local", "earth_memory": local_data}

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "dry"
    if cmd == "sync":
        print(json.dumps(sync_all(emergency="--emergency" in sys.argv), indent=2))
    elif cmd in ("earth", "payal"):
        print(json.dumps(fetch_earth_memory_with_failover(), indent=2))
    else:
        b = collect_brain_bundle()
        print(json.dumps({"files_count": len(b["files"]), "checksum": b["checksum"]}))
