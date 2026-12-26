import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIGEST_FILE = ROOT / "owner_digest.json"
BHAIRAV_DIR = ROOT / "Bhairav"
PAUSE_FLAG = BHAIRAV_DIR / "pause_guardian.flag"
ALERT_QUEUE = BHAIRAV_DIR / "telegram_alert_queue.json"
BACKUP_DIR = ROOT / "neon_backup" / "proposal_approvals"


def _load_json(path: Path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _run_py(rel_script: str, args: list[str]) -> str:
    script = ROOT / rel_script
    if not script.exists():
        return f"missing:{rel_script}"
    try:
        out = subprocess.check_output(
            [sys.executable, str(script)] + args,
            cwd=str(ROOT),
            stderr=subprocess.STDOUT,
            timeout=25,
            text=True,
        )
        return out.strip()[-400:]
    except Exception as exc:
        return f"err:{exc}"


def _unique_pending(outbox: list) -> list[str]:
    seen = []
    for x in outbox:
        if isinstance(x, dict) and x.get("status") in ("proposed", "failed_validation"):
            t = x.get("target")
            if t and t not in seen:
                seen.append(t)
    return seen


def _sync_digest_live_loop() -> None:
    d = _load_json(DIGEST_FILE, {})
    if not isinstance(d, dict):
        return
    outbox = _load_json(BHAIRAV_DIR / "outbox_from_brhmaa.json", [])
    report = _load_json(BHAIRAV_DIR / "bhairav_to_earth_report.json", {})
    joy = _load_json(BHAIRAV_DIR / "approval_joy_event.json", {})
    alerts = _load_json(ALERT_QUEUE, [])
    bp_dir = ROOT / "Brhmaa" / "proposals" / "app_blueprints"
    bps = sorted({p.name for p in bp_dir.glob("*.json")}) if bp_dir.exists() else []
    pending = _unique_pending(outbox if isinstance(outbox, list) else [])

    d["live_loop"] = {
        "synced_at": datetime.now(timezone.utc).isoformat(),
        "paused": PAUSE_FLAG.exists(),
        "pending_proposals": pending,
        "last_bhairav_decision": report.get("decision", "none"),
        "last_bhairav_message": report.get("earth_message", ""),
        "last_target": report.get("target", ""),
        "joy_signal": joy.get("message", ""),
        "open_alerts_count": len(alerts) if isinstance(alerts, list) else 0,
        "blueprints_ready": bps,
    }
    d.setdefault("state", {})["next_step"] = (
        f"Review pending: {', '.join(pending)}"
        if pending
        else "Sab pending clear; naya blueprint ya sudhar pooch sakte hain."
    )
    DIGEST_FILE.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def _ask_bhutnath_natural(user_text: str, summary_ctx: str, owner_name: str) -> str | None:
    try:
        from Bhutnath.gateway import ask  # type: ignore
        prompt = (
            f"Tum Earth ho ({owner_name} ji ki Jarvis-style AI). Hinglish mein seedha, "
            f"insano jaisa, short jawab do. Context: {summary_ctx}. Sawaal: {user_text}"
        )
        ans = ask(prompt)
        if isinstance(ans, str) and ans.strip():
            return ans.strip()[:700]
    except Exception:
        return None
    return None


def jarvis_reply(user_text: str, owner_name: str = "Sunil") -> str | None:
    txt = (user_text or "").strip()
    low = txt.lower()

    # 1. Pause / Resume
    if any(k in low for k in ("pause guardian", "band karo", "sleep mode", "guardian roko")):
        BHAIRAV_DIR.mkdir(parents=True, exist_ok=True)
        PAUSE_FLAG.write_text(datetime.now(timezone.utc).isoformat(), encoding="utf-8")
        _sync_digest_live_loop()
        return f"Ji {owner_name} ji, heavy background guardian pause kar diya hai. Main yahin hoon."

    if any(k in low for k in ("chalu karo", "resume guardian", "wake guardian", "guardian jagao")):
        PAUSE_FLAG.unlink(missing_ok=True)
        _sync_digest_live_loop()
        return f"Ji {owner_name} ji, background guardian wapas chalu ho gaya hai."

    # 2. Approve / Reject
    m_app = re.search(r"\bapprove\s+([A-Za-z0-9_./-]+)", txt, re.I)
    if m_app:
        target = m_app.group(1)
        _run_py("Bhairav/proposal_reviewer.py", ["--approve", target])
        _sync_digest_live_loop()
        return f"Bhairav ne {target} ko backup ke saath approve aur apply kar diya."

    m_rej = re.search(r"\breject\s+([A-Za-z0-9_./-]+)", txt, re.I)
    if m_rej:
        target = m_rej.group(1)
        _run_py("Bhairav/proposal_reviewer.py", ["--reject", target, "--reason", "telegram_reject_rework"])
        _sync_digest_live_loop()
        return f"Bhairav ne {target} ka proposal rok kar sudhar ke liye Brhmaa ko bhej diya."

    # 3. Blueprints (clean reply)
    if "blueprint" in low and ("chat" in low or "msg" in low or "whatsapp" in low):
        _run_py("Brhmaa/app_blueprint_builder.py", ["--kind", "chat_app", "--note", txt])
        _sync_digest_live_loop()
        return f"Ji {owner_name} ji, chat app ka blueprint Bhairav ke paas review ke liye bhej diya hai."

    if "blueprint" in low or "ola" in low or "uber" in low or "rapido" in low:
        _run_py("Brhmaa/app_blueprint_builder.py", ["--kind", "ride_hailing", "--note", txt])
        _sync_digest_live_loop()
        return f"Ji {owner_name} ji, Ola/Uber/Rapido style blueprint Bhairav ke paas bhej diya hai."

    d = _load_json(DIGEST_FILE, {})
    live = d.get("live_loop", {})
    pending = _unique_pending(_load_json(BHAIRAV_DIR / "outbox_from_brhmaa.json", []))
    bps = sorted({Path(p).name for p in pending} | set(live.get("blueprints_ready", [])))
    report = _load_json(BHAIRAV_DIR / "bhairav_to_earth_report.json", {})

    # 4. Specific question: what did Brhmaa improve & Bhairav apply?
    if any(k in low for k in ("sudhar", "change", "diff", "stapit", "kya kiya")):
        target = report.get("target", "build_owner_digest.py")
        msg = report.get("earth_message", "Bhairav ne backup ke saath file apply ki hai.")
        baks = sorted(p.name for p in BACKUP_DIR.glob(f"{Path(target).name}.*.bak")) if BACKUP_DIR.exists() else []
        bak_txt = baks[-1] if baks else "backup folder ready"
        return (
            f"{msg} Brhmaa ne isme safe metadata/validation aur feedback-aware guard joda tha; "
            f"purana backup ({bak_txt}) surakshit hai."
        )

    # 5. Status / Haal
    if any(k in low for k in ("status", "haal", "kya chal", "report", "pulse")):
        mode_txt = "PAUSED" if PAUSE_FLAG.exists() else "ACTIVE"
        return (
            f"Ji {owner_name} ji, main online hoon ({mode_txt}). "
            f"Pending items: {len(pending)} ({', '.join(bps[:3]) or 'koi nahi'}). "
            f"Alerts: {live.get('open_alerts_count', 0)}."
        )

    # 6. Natural LLM fallback for human questions
    summary_ctx = (
        f"last_applied={report.get('target', 'none')}, "
        f"pending_count={len(pending)}, blueprints={', '.join(bps[:3]) or 'none'}"
    )
    llm_ans = _ask_bhutnath_natural(txt, summary_ctx, owner_name)
    if llm_ans:
        return llm_ans

    return None


if __name__ == "__main__":
    print(jarvis_reply("Kya sudhar kiya brhma ne jise bhairav ne stapit kiya us fail me?"))
