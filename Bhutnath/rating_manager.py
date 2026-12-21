import json, time
from pathlib import Path

P = Path(__file__).resolve().parent / "models.json"

def load_models() -> dict:
    return json.loads(P.read_text(encoding="utf-8"))

def save_models(d: dict):
    P.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

def _sort_cat(arr: list[dict], max_ms: int = 25000):
    now = int(time.time())
    def _key(x: dict):
        q = 1 if int(x.get("quarantined_until", 0)) > now else 0
        ms = int(x.get("avg_ms", 0))
        slow = 1 if (ms > max_ms and float(x.get("rating", 0)) < 7.0) else 0
        return (q, slow, -float(x.get("rating", 0.0)), ms if ms > 0 else 999999)
    arr.sort(key=_key)

def reward(cat: str, prov: str, model: str, elapsed_ms: int = 0, delta: float = 0.25):
    d = load_models()
    max_ms = int(d.get("max_acceptable_ms", 25000))
    arr = d.setdefault("categories", {}).setdefault(cat, [])
    for x in arr:
        if x.get("provider") == prov and x.get("model") == model:
            prev = int(x.get("avg_ms", 0))
            avg = elapsed_ms if prev <= 0 else int(prev * 0.7 + elapsed_ms * 0.3)
            x["avg_ms"] = avg
            adj = delta if avg <= max_ms else -0.4
            x["rating"] = round(min(10.0, max(0.5, float(x.get("rating", 3.0)) + adj)), 2)
            x["fails"] = 0
            x["quarantined_until"] = 0
    _sort_cat(arr, max_ms)
    save_models(d)

def penalize(cat: str, prov: str, model: str, reason: str = "", delta: float = 0.8):
    d = load_models()
    now = int(time.time())
    ttl = int(d.get("quarantine_ttl_sec", 2592000))
    max_ms = int(d.get("max_acceptable_ms", 25000))
    arr = d.setdefault("categories", {}).setdefault(cat, [])
    keep = []
    for x in arr:
        if x.get("provider") == prov and x.get("model") == model:
            x["rating"] = round(max(0.1, float(x.get("rating", 3.0)) - delta), 2)
            x["fails"] = int(x.get("fails", 0)) + 1
            if x["fails"] >= 5:
                x["quarantined_until"] = now + ttl
                dorm = d.setdefault("dormant_models", [])
                dorm.append({
                    "category": cat, "provider": prov, "model": model,
                    "since": now, "recheck_after": now + ttl, "reason": reason[:160],
                })
                d["dormant_models"] = dorm[-50:]
                continue
        keep.append(x)
    _sort_cat(keep, max_ms)
    d["categories"][cat] = keep
    save_models(d)

def record_caller_pref(caller: str, cat: str, prov: str, model: str):
    if not caller:
        return
    d = load_models()
    d.setdefault("caller_prefs", {})[caller] = {"category": cat, "provider": prov, "model": model, "ts": int(time.time())}
    save_models(d)

def get_caller_pref(caller: str, cat: str):
    if not caller:
        return None
    p = load_models().get("caller_prefs", {}).get(caller)
    return p if (p and p.get("category") == cat) else None
