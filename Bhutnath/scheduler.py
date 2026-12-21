import time
from Bhutnath.rating_manager import load_models, save_models
from Bhutnath.model_scout import discover_models_and_docs
def run_scout_if_due(force=False):
    d = load_models(); now = int(time.time())
    if force or (now - int(d.get("last_scout_ts", 0))) >= int(d.get("scout_interval_sec", 21600)):
        d = discover_models_and_docs(); d["last_scout_ts"] = now; save_models(d)
