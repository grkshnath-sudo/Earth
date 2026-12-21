import json, urllib.request
from pathlib import Path
from Bhutnath.token_manager import get_keys
from Bhutnath.rating_manager import load_models, save_models
ROOT = Path(__file__).resolve().parent.parent
def _get(url, headers=None):
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=12) as r:
        return json.loads(r.read().decode("utf-8"))
def discover_models_and_docs():
    d = load_models(); found = {"groq": [], "openrouter_free": [], "gemini": []}
    gk = get_keys("groq")
    if gk:
        try: found["groq"] = [m["id"] for m in _get("https://api.groq.com/openai/v1/models", {"Authorization": f"Bearer {gk[0]}"}).get("data", [])][:10]
        except Exception: pass
    try:
        for m in _get("https://openrouter.ai/api/v1/models").get("data", []):
            mid, pr = m.get("id", ""), m.get("pricing", {})
            if mid.endswith(":free") or (str(pr.get("prompt", "1")) == "0" and str(pr.get("completion", "1")) == "0"):
                found["openrouter_free"].append(mid)
        found["openrouter_free"] = found["openrouter_free"][:15]
    except Exception: pass
    mk = get_keys("gemini")
    if mk:
        try:
            for m in _get(f"https://generativelanguage.googleapis.com/v1beta/models?key={mk[0]}").get("models", []):
                if "generateContent" in m.get("supportedGenerationMethods", []):
                    found["gemini"].append(m["name"].replace("models/", ""))
            found["gemini"] = found["gemini"][:10]
        except Exception: pass
    for mid in found["openrouter_free"]:
        low = mid.lower()
        cat = "coding" if ("coder" in low or "code" in low) else ("thinking" if ("r1" in low or "reason" in low) else "chat")
        if mid not in [x["model"] for x in d["categories"][cat]]:
            d["categories"][cat].append({"provider": "openrouter", "model": mid, "rating": 3.5, "fails": 0})
    d["recommended_better_providers"] = ["OpenRouter Free Reasoning/Coder pool"] if any("deepseek" in x.lower() for x in found["openrouter_free"]) else []
    save_models(d); write_how_to_use(d); return d
def write_how_to_use(d):
    alert = "ALERT - TOKEN_ALERT.txt dekho" if (ROOT / "TOKEN_ALERT.txt").exists() else "OK"
    best = "\n".join(f"- {x}" for x in d.get("recommended_better_providers", [])) or "- Current providers hi best verified hain."
    (ROOT / "HOW_TO_USE.md").write_text(f"# Bhutnath Guide\n\n```python\nfrom Bhutnath.gateway import ask\nprint(ask('Namaste'))\n```\n\nAlert: `{alert}`\n\n## Better Providers\n{best}\n", encoding="utf-8")
