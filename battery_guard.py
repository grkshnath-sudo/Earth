import json
import subprocess


def get_battery_pct() -> int:
    try:
        out = subprocess.check_output(["termux-battery-status"], timeout=3, text=True)
        data = json.loads(out)
        return int(data.get("percentage", 100))
    except Exception:
        return 100


def is_heavy_work_allowed(min_pct: int = 20) -> bool:
    return get_battery_pct() >= min_pct


if __name__ == "__main__":
    pct = get_battery_pct()
    print(f"Battery: {pct}% | Heavy work allowed: {is_heavy_work_allowed()}")
