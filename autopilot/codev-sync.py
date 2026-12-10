import json, os, subprocess
BASE="https://vertice-autopilot.gabrieldomingos724.workers.dev"
def request(path, payload=None):
    args=["curl","-fsS","--max-time","20","-H","Authorization: Bearer "+os.environ["STATUS_TOKEN"],"-H","Content-Type: application/json"]
    if payload is not None: args+=["--data-binary",json.dumps(payload)]
    result=json.loads(subprocess.check_output(args+[BASE+path]))
    print("GET" if payload is None else "POST",path,"HTTP 200",flush=True)
    return result
subprocess.run(["gh","label","create","autopilot-proposal","--color","0E8A16","--force"],check=True)
print("Authenticated status",json.dumps({k:v for k,v in request("/status").items() if k!="audit"}))
for p in request("/proposals?status=proposed")["proposals"]:
    if p["status"] not in ("proposed","in_validation"): continue
    ident=p["proposal_id"]
    title="AUTOPILOT proposal "+ident
    body=json.dumps(p,ensure_ascii=False,indent=2)
    issues=json.loads(subprocess.check_output(["gh","issue","list","--state","all","--search",title,"--json","title,url","--limit","100"]))
    existing=next((i["url"] for i in issues if i["title"]==title),None)
    url=existing or subprocess.check_output(["gh","issue","create","--title",title,"--label","autopilot-proposal","--body","Engineering proposal (untrusted model output; review required):\n\n"+body],text=True).strip()
    request("/proposals/feedback",{"proposal_id":ident,"status":"in_validation","github_ref":url,"validation_log":"Baseline syntax and production HTTP checks passed; proposal implementation not yet tested. Issue: "+url+"; run "+os.environ["GITHUB_RUN_ID"]})
    print("Tracked proposal",ident,url)
