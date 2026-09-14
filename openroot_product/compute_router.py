"""Offline-first compute router with online compounding escalation.

Rule: LOCAL ALWAYS ELIGIBLE. Cloud is consulted only when BOTH hold:
  (a) network reachable, (b) EMA-measured local ETA exceeds the value
      threshold (task worth waiting for local) — i.e., waiting is the
      expensive choice, not the cheap one.
ETA accounting reuses the PoPW ledger: every execution writes latency,
so the router learns real per-model cost per unit of work on YOUR hardware.
"""
import json, sqlite3, time, urllib.request

DB = "/home/jesse/openroot/data/poww_tax_ledger.db"
ALPHA = 0.3  # EMA weight

def _net_ok(timeout=2.0):
    try:
        urllib.request.urlopen("https://dns.google/resolve?name=example.com",
                               timeout=timeout)
        return True
    except Exception:
        return False

def record_eta(model, task_kind, seconds, success):
    c = sqlite3.connect(DB)
    c.execute("""CREATE TABLE IF NOT EXISTS model_eta
      (model TEXT, task_kind TEXT, seconds REAL, success INT, ts REAL)""")
    c.execute("INSERT INTO model_eta VALUES (?,?,?,?,?)",
              (model, task_kind, seconds, 1 if success else 0, time.time()))
    c.commit(); c.close()

def ema_eta(model, task_kind):
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try:
        rows = c.execute("SELECT seconds, success FROM model_eta WHERE model=? AND task_kind=?"
                         " ORDER BY ts DESC LIMIT 20", (model, task_kind)).fetchall()
    finally:
        c.close()
    if not rows: return None
    eta = None
    for secs, ok in reversed(rows):
        v = secs if ok else secs * 4  # failures cost retries — penalize
        eta = v if eta is None else ALPHA * v + (1 - ALPHA) * eta
    return eta

def route(task_kind, task_value_seconds=30.0, local_model="qwen2.5-coder:7b",
           local_endpoint="http://localhost:11434/api/generate"):
    """Returns plan dict: {'executor': 'local'|'cloud'|'local-retry', ...}"""
    local_eta = ema_eta(local_model, task_kind)
    online = _net_ok()
    if local_eta is None or local_eta <= task_value_seconds:
        return {"executor": "local", "reason": "offline-capable, ETA within value",
                "online_used": False}
    if online:
        return {"executor": "cloud", "reason": f"local ETA {local_eta:.0f}s exceeds "
                f"value {task_value_seconds:.0f}s and network up — compound now",
                "online_used": True}
    return {"executor": "local", "reason": f"network down, accepting {local_eta:.0f}s",
            "online_used": False}
