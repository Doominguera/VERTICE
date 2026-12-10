import json, os, urllib.request, urllib.error, subprocess
BASE="https://vertice-autopilot.gabrieldomingos724.workers.dev"
def request(path, payload=None):
    req=urllib.request.Request(BASE+path, data=None if payload is None else json.dumps(payload).encode(), headers={"Authorization":"Bearer "+os.environ["STATUS_TOKEN"],"Content-Type":"application/json","User-Agent":"VERTICE-Codev-GitHub-Actions/1.0","Accept":"application/json"})
    try:
        with urllib.request.urlopen(req,timeout=20) as r:
            print(req.get_method(),path,"HTTP",r.status,flush=True)
            return json.load(r)
    except urllib.error.HTTPError as e:
        print(req.get_method(),path,"HTTP",e.code,"server",e.headers.get("Server"),"cf-ray",e.headers.get("CF-Ray"),flush=True)
        raise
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
