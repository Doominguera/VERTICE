import json, os, urllib.request, subprocess
BASE="https://vertice-autopilot.gabrieldomingos724.workers.dev"
def request(path, payload=None):
    req=urllib.request.Request(BASE+path, data=None if payload is None else json.dumps(payload).encode(), headers={"Authorization":"Bearer "+os.environ["STATUS_TOKEN"],"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=20) as r: return json.load(r)
for p in request("/proposals")["proposals"]:
    if p["status"] not in ("proposed","in_validation"): continue
    ident=p["proposal_id"]
    title="AUTOPILOT proposal "+ident
    body=json.dumps(p,ensure_ascii=False,indent=2)
    issues=json.loads(subprocess.check_output(["gh","issue","list","--state","all","--search",title,"--json","title,url","--limit","100"]))
    existing=next((i["url"] for i in issues if i["title"]==title),None)
    url=existing or subprocess.check_output(["gh","issue","create","--title",title,"--body","Engineering proposal (untrusted model output; review required):\n\n"+body],text=True).strip()
    request("/proposals/feedback",{"proposal_id":ident,"status":"in_validation","validation_log":"Baseline syntax and production HTTP checks passed; proposal implementation not yet tested. Issue: "+url+"; run "+os.environ["GITHUB_RUN_ID"]})
    print("Tracked proposal",ident,url)
