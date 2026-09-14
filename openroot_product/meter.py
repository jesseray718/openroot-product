"""PoPW usage metering. Every API call becomes a chained revenue-events
record (metered units), feeding billing + grant deliverable verification."""
import hashlib, json, sqlite3, time

DB = "/home/jesse/openroot/data/poww_tax_ledger.db"
TABLE = """CREATE TABLE IF NOT EXISTS api_usage (
  id INTEGER PRIMARY KEY, ts REAL NOT NULL, api_key TEXT NOT NULL,
  endpoint TEXT NOT NULL, args_json TEXT NOT NULL, result_json TEXT NOT NULL,
  compute_joules_est REAL DEFAULT 0.0,
  sha256 TEXT NOT NULL, prev_hash TEXT);"""

def init():
    c = sqlite3.connect(DB); c.executescript(TABLE); c.commit(); c.close()

def meter(api_key: str, endpoint: str, args: dict, result: dict) -> str:
    c = sqlite3.connect(DB)
    prev = c.execute("SELECT sha256 FROM api_usage ORDER BY id DESC LIMIT 1").fetchone()
    ph = prev[0] if prev else "GENESIS"
    ts = time.time()
    payload = json.dumps([ts, api_key, endpoint, args, result],
                         sort_keys=True, default=str).encode()
    d = hashlib.sha256(ph.encode() + payload).hexdigest()
    c.execute("INSERT INTO api_usage (ts,api_key,endpoint,args_json,result_json,sha256,prev_hash)"
              " VALUES (?,?,?,?,?,?,?)", (ts, api_key, endpoint,
              json.dumps(args, default=str), json.dumps(result, default=str), d, ph))
    c.commit(); c.close()
    return d

def usage_summary(api_key: str) -> dict:
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = c.execute("SELECT COUNT(*), SUM(compute_joules_est) FROM api_usage"
                     " WHERE api_key=?", (api_key,)).fetchone()
    c.close()
    return {"api_key": api_key, "calls": rows[0] or 0, "joules_est": rows[1] or 0.0}
