import json, time, urllib.error, urllib.request
from Bhutnath.token_manager import get_keys, report_token_issue, clear_token_alert
from Bhutnath.rating_manager import load_models, reward, penalize, get_caller_pref, record_caller_pref

def _post(url: str, payload: dict, headers: dict | None = None, timeout: int = 10) -> dict:
    h = {"Content-Type": "application/json", **(headers or {})}
    req = urllib.request.Request(url, json.dumps(payload).encode("utf-8"), h, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))

def call_provider(prov: str, model: str, prompt: str, timeout: int = 10) -> str:
    keys = get_keys(prov)
    if not keys:
        raise RuntimeError(f"No key: {prov}")
    last_err = None
    for k in keys:
        try:
            if prov == "groq":
                res = _post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    {"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": 0.4},
                    {"Authorization": f"Bearer {k}"},
                    timeout=timeout,
                )
                out = res["choices"][0]["message"]["content"].strip()
            elif prov == "openrouter":
                res = _post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    {"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": 0.4},
                    {"Authorization": f"Bearer {k}", "HTTP-Referer": "https://github.com/earth-bhutnath", "X-Title": "Bhutnath"},
                    timeout=timeout,
                )
                out = res["choices"][0]["message"]["content"].strip()
            elif prov == "gemini":
                res = _post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={k}",
                    {"contents": [{"parts": [{"text": prompt}]}]},
                    timeout=timeout,
                )
                out = res["candidates"][0]["content"]["parts"][0]["text"].strip()
            else:
                raise RuntimeError(f"Unknown provider: {prov}")
            clear_token_alert(prov)
            if out:
                return out
            last_err = RuntimeError("Empty response")
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code in (401, 403):
                report_token_issue(prov, f"HTTP {e.code} on {model}")
            continue
        except Exception as e:
            last_err = e
            continue
    raise RuntimeError(f"{prov}/{model}: {last_err}")

def run_with_fallback(cat: str, prompt: str, caller: str = "") -> str:
    d = load_models()
    now = int(time.time())
    max_ms = int(d.get("max_acceptable_ms", 25000))
    pool = [
        x for x in d.get("categories", {}).get(cat, [])
        if int(x.get("quarantined_until", 0)) <= now
        and not str(x.get("model", "")).startswith("~")
    ]
    pool.sort(key=lambda x: (1 if int(x.get("avg_ms", 0)) > max_ms else 0, -float(x.get("rating", 0))))
    pref = get_caller_pref(caller, cat)
    if pref:
        pool.sort(key=lambda x: 0 if (x.get("provider") == pref.get("provider") and x.get("model") == pref.get("model")) else 1)

    deadline = time.monotonic() + 25.0
    errs = []
    for x in pool[:5]:
        if time.monotonic() > deadline:
            break
        prov, model = x["provider"], x["model"]
        t0 = time.monotonic()
        try:
            ans = call_provider(prov, model, prompt, timeout=10)
            ms = int((time.monotonic() - t0) * 1000)
            reward(cat, prov, model, elapsed_ms=ms)
            record_caller_pref(caller, cat, prov, model)
            return ans
        except Exception as e:
            penalize(cat, prov, model, reason=str(e))
            errs.append(f"{prov}/{model}: {e}")
    report_token_issue("bhutnath", f"Category '{cat}' exhausted: {' | '.join(errs[-2:])}")
    raise RuntimeError(f"Category '{cat}' me koi model jawab nahi de saka.")
