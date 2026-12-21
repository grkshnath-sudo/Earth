import json, sys
from pathlib import Path
try:
    from Sync_Vault.git_worker import pull
    from Sync_Vault.cloud_brain_worker import fetch_earth_memory_with_failover
except ImportError:
    from git_worker import pull
    from cloud_brain_worker import fetch_earth_memory_with_failover

ROOT = Path(__file__).resolve().parent

def restore(pull_git: bool = True) -> dict:
    git_res = pull() if pull_git else {"skipped": True}
    brain_res = fetch_earth_memory_with_failover()
    return {"git": git_res, "brain_source": brain_res.get("source"), "has_earth_memory": bool(brain_res.get("earth_memory"))}

if __name__ == "__main__":
    print(json.dumps(restore(pull_git="--no-git" not in sys.argv), indent=2))
