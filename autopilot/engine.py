import datetime as dt
import json, os, time, urllib.request, urllib.error, hashlib
from pathlib import Path

MODEL = "gemini-3.1-flash-lite"
STARTS = [0,250,500,750,1000]
DURATION = 240

def log(event, **fields):
    print(json.dumps(dict(timestamp=dt.datetime.now(dt.timezone.utc).isoformat(),event=event,**fields)),flush=True)

def plan():
    key=os.environ.get("GEMINI_API_KEY")
    if not key: raise RuntimeError("GEMINI_API_KEY missing")
    if os.getenv("AUTOPILOT_MODEL",MODEL)!=MODEL: raise RuntimeError("Model not allowed")
    if os.getenv("AUTOPILOT_FREE_TIER_CONFIRMED")!="true": raise RuntimeError("Free tier not confirmed")
    data={"contents":[{"parts":[{"text":"Choose one task: inventory or integrity. Return only the task name. Inventory counts project files; integrity hashes index.html."}]}],"generationConfig":{"maxOutputTokens":32}}
    for attempt in range(3):
        start=time.monotonic()
        try:
            req=urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models/"+MODEL+":generateContent",data=json.dumps(data).encode(),headers={"x-goog-api-key":key,"Content-Type":"application/json"})
            with urllib.request.urlopen(req,timeout=30) as r:
                result=json.load(r)
                log("gemini",model=MODEL,http=r.status,latency_ms=round((time.monotonic()-start)*1000),usage=result.get("usageMetadata",{}))
            choice=result["candidates"][0]["content"]["parts"][0]["text"].strip().lower()
            if choice not in ("inventory","integrity"): raise RuntimeError("Invalid task")
            log("plan",task=choice)
            return choice
        except urllib.error.HTTPError as e:
            log("api_error",http=e.code,attempt=attempt)
            if e.code==429 or e.code not in (500,502,503,504) or attempt==2: raise RuntimeError("Gemini HTTP "+str(e.code)) from None
        except (TimeoutError,urllib.error.URLError):
            log("network_error",attempt=attempt)
            if attempt==2: raise
        time.sleep(2**attempt)

def execute(task, root, out):
    if task=="inventory":
        result={"files":sum(1 for p in root.glob("*") if p.is_file())}
    elif task=="integrity":
        result={"sha256":hashlib.sha256((root/"index.html").read_bytes()).hexdigest()}
    else: raise ValueError("Task not allowed")
    out.write_text(json.dumps(result))
    assert json.loads(out.read_text())==result
    log("executed",task=task,result=result)

def state_at(minute):
    for i,start in enumerate(STARTS):
        if start<=minute<start+DURATION: return ("running",i+1)
        if i<4 and start+DURATION<=minute<STARTS[i+1]: return ("pause",i+1)
    return ("idle",0)

def save(path,state):
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state))
    tmp.replace(path)

def run():
    if os.getenv("AUTOPILOT_ENABLED")!="true":
        log("paused"); return
    root=Path("."); directory=Path("autopilot-state"); directory.mkdir(exist_ok=True)
    path=directory/"checkpoint.json"
    now=dt.datetime.now(dt.timezone(dt.timedelta(hours=-3)))
    phase,cycle=state_at(now.hour*60+now.minute)
    if phase!="running": log("outside_window"); return
    state={"day":now.date().isoformat(),"cycle":cycle,"failures":0,"done":False}
    if path.exists():
        old=json.loads(path.read_text())
        if (old["day"],old["cycle"])==(state["day"],cycle): state=old
    try:
        if not state["done"]:
            if state["failures"]>=1: raise RuntimeError("Circuit open")
            task=plan()
            execute(task,root,directory/"result.json")
            state["done"]=True
            save(path,state)
        while True:
            now=dt.datetime.now(dt.timezone(dt.timedelta(hours=-3)))
            if state_at(now.hour*60+now.minute)!=("running",cycle) or (root/"autopilot/STOP").exists(): break
            log("heartbeat",cycle=cycle)
            save(path,state)
            time.sleep(30)
    except Exception:
        state["failures"]+=1
        save(path,state)
        log("circuit_open",cycle=cycle)
        raise

if __name__=="__main__": run()
