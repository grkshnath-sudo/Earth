import json, threading, time, urllib.parse, urllib.request
from pathlib import Path
from Bhutnath.token_manager import load_env
from Earth_main import handle_message

ROOT = Path(__file__).resolve().parent
OFF = ROOT / ".tg_offset"

def tg(token, method, params=None, timeout=35):
    url = f"https://api.telegram.org/bot{token}/{method}"
    data = urllib.parse.urlencode(params or {}).encode("utf-8")
    with urllib.request.urlopen(urllib.request.Request(url, data=data, method="POST"), timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))

def _typing_loop(token, cid, stop_evt):
    while not stop_evt.is_set():
        try:
            tg(token, "sendChatAction", {"chat_id": cid, "action": "typing"}, timeout=10)
        except Exception:
            pass
        stop_evt.wait(4.0)

def main():
    env = load_env()
    token = env.get("TELEGRAM_BOT_TOKEN", "").strip()
    allowed = env.get("TELEGRAM_ALLOWED_CHAT_ID", "").strip()
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN missing")
    offset = int(OFF.read_text().strip()) if OFF.exists() and OFF.read_text().strip().isdigit() else 0
    print("Postman (Earth_main direct + typing heartbeat) running...", flush=True)
    while True:
        try:
            res = tg(token, "getUpdates", {"offset": offset, "timeout": 20}, timeout=35)
            for u in res.get("result", []):
                offset = u["update_id"] + 1
                OFF.write_text(str(offset), encoding="utf-8")
                m = u.get("message") or u.get("edited_message")
                if not m:
                    continue
                cid = str(m["chat"]["id"])
                txt = (m.get("text") or "").strip()
                if not txt or (allowed and cid != allowed):
                    continue
                if txt == "/myid":
                    tg(token, "sendMessage", {"chat_id": cid, "text": f"chat_id: {cid}"})
                    continue
                stop_evt = threading.Event()
                th = threading.Thread(target=_typing_loop, args=(token, cid, stop_evt), daemon=True)
                th.start()
                t0 = time.time()
                try:
                    ans = handle_message(txt, owner_name="Sunil")
                except Exception as e:
                    ans = f"Earth_main error: {e}"
                finally:
                    stop_evt.set()
                    th.join(timeout=1.0)
                dt = round(time.time() - t0, 1)
                print(f"reply_in={dt}s cid={cid}", flush=True)
                for i in range(0, len(ans), 3900):
                    tg(token, "sendMessage", {"chat_id": cid, "text": ans[i:i+3900]})
        except Exception as e:
            print("Retry:", e, flush=True)
            time.sleep(2)

if __name__ == "__main__":
    main()
