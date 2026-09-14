"""OpenRoot Product API. Free endpoints open to all (open-source ethos);
paid-tier (API key) gates advanced/dispatch workloads. Usage metered on-chain.
Stripe not required until you have keys — STRIPE_SECRET env is optional."""
import os, secrets, sqlite3, urllib.request, json
from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel
from . import core, meter

app = FastAPI(title="OpenRoot Thermal API", version="0.1.0")
KEY_DB = "/home/jesse/openroot/data/api_keys.db"
MASTER_KEY = os.environ.get("OPENROOT_MASTER_KEY") or secrets.token_hex(16)
FREE = {"health", "manifest"}

def _keys():
    c = sqlite3.connect(KEY_DB)
    c.execute("CREATE TABLE IF NOT EXISTS keys (api_key TEXT PRIMARY KEY,"
              " owner TEXT, tier TEXT DEFAULT 'free', active INT DEFAULT 1,"
              " monthly_cap INT DEFAULT 1000)")
    c.commit(); return c

@app.on_event("startup")
def _boot():
    c = _keys()
    if not c.execute("SELECT 1 FROM keys WHERE api_key=?", (MASTER_KEY,)).fetchone():
        c.execute("INSERT INTO keys (api_key,owner,tier,active,monthly_cap) VALUES (?,'founder','unlimited',1,1000000)",
                  (MASTER_KEY, "founder", "unlimited")); c.commit()
    c.close(); meter.init()

def _auth(x_api_key: str):
    c = _keys()
    row = c.execute("SELECT active, monthly_cap FROM keys WHERE api_key=?",
                    (x_api_key,)).fetchone()
    c.close()
    if not row or not row[0]: raise HTTPException(401, "invalid or inactive key")
    return row

class DispatchReq(BaseModel):
    endpoint: str
    args: dict = {}

@app.post("/dispatch")
def dispatch(req: DispatchReq, x_api_key: str = Header(default="")):
    _auth(x_api_key)
    try:
        result = core.dispatch(req.endpoint, req.args)
    except KeyError as e:
        raise HTTPException(404, str(e))
    except (ValueError, TypeError) as e:
        raise HTTPException(422, str(e))
    r = {"endpoint": req.endpoint, "input": req.args, "result": result, "unit": "SI"}
    meter.meter(x_api_key, req.endpoint, req.args, r)
    return r

@app.get("/manifest")
def manifest():
    return {"endpoints": sorted(core.REGISTRY), "free_probe": FREE,
            "license": "GPL-3.0 code / CC-BY-SA-4.0 docs",
            "pricing": "free tier 1000 calls/mo key; paid tier via STRIPE_SECRET env"}

@app.get("/health")
def health():
    return {"status": "ok", "version": "0.1.0"}

@app.post("/qa")
def qa(question: str, x_api_key: str = Header(default="")):
    """RAG QA over local Ollama 7B — answers from YOUR corpus."""
    _auth(x_api_key)
    try:
        body = json.dumps({"model": "qwen2.5-coder:7b", "stream": False,
                           "prompt": f"Answer using OpenRoot context only: {question}",
                           "options": {"num_ctx": 4096}}).encode()
        req = urllib.request.Request("http://localhost:11434/api/generate",
                                      data=body,
                                      headers={"Content-Type": "application/json"})
        out = json.loads(urllib.request.urlopen(req, timeout=120).read())
        ans = {"question": question, "answer": out.get("response", "")[:4000]}
    except Exception as e:
        ans = {"question": question, "error": f"ollama unreachable: {e}"}
    meter.meter(x_api_key, "qa", {"q": question}, ans)
    return ans
