import json,os,subprocess,pathlib,sys,tempfile,re
from patch_engine import digest,apply
from sandbox_runner import run,MODE
import shutil
from report_gate import approved
def cmd(*a): return subprocess.check_output(a,text=True).strip()
def request(path,payload=None):
 a=['curl','-sS','--max-time','20','-w','\n%{http_code}','-H','Authorization: Bearer '+os.environ['STATUS_TOKEN'],'-H','Content-Type: application/json']
 if payload is not None:a+=['--data-binary',json.dumps(payload)]
 body,code=cmd(*a,'https://vertice-autopilot.gabrieldomingos724.workers.dev'+path).rsplit('\n',1)
 print(('GET' if payload is None else 'POST'),path,'HTTP',code,flush=True)
 if code!='200': raise RuntimeError('HTTP '+code+' '+str(json.loads(body).get('error','unknown')))
 return json.loads(body)
def feedback(p,state,url,log):
 request('/proposals/feedback',dict(proposal_id=p['proposal_id'],status=state,github_ref=url,validation_log=log[-3500:]))
def branch(p):
 i=p['proposal_id']
 if not re.fullmatch('[A-Za-z0-9_:-]{1,100}',i): raise ValueError('proposal id')
 return 'autopilot/proposal-'+i.replace(':','-')
mode=sys.argv[1]; folder=pathlib.Path(os.environ['RUNNER_TEMP']); package=folder/'package.json';report=folder/'report.json'
if mode=='prepare':
 status=request('/status');print(json.dumps({k:status.get(k) for k in ('day','cycle','phase','quota_used','quota_remaining','last_cron_heartbeat','last_operational_result','proposals_summary')},ensure_ascii=False));ps=request('/proposals')['proposals'];base=cmd('git','rev-parse','HEAD');items=[]
 for p in ps:
  if p['status'] not in ('proposed','in_validation'):continue
  branch(p);title='AUTOPILOT proposal '+p['proposal_id']
  url=p.get('github_ref') or ''
  if not re.fullmatch(r'https://github.com/Doominguera/VERTICE/issues/[0-9]+',url):
   issues=json.loads(cmd('gh','api','--paginate','--slurp','repos/Doominguera/VERTICE/issues?state=all&per_page=100'))
   url=next((i['html_url'] for page in issues for i in page if i['title']==title and 'pull_request' not in i),None) or cmd('gh','issue','create','--title',title,'--body',json.dumps(p,ensure_ascii=False))
  print('Proposal',p['proposal_id'],p['status'],url,flush=True)
  feedback(p,'in_validation',url,'Prepared for validation')
  edits=p.get('edits')
  if isinstance(edits,str):edits=json.loads(edits)
  if edits:
   try:items.append(dict(p=p,edits=edits,hash=digest(base,edits),url=url))
   except ValueError as e:feedback(p,'rejected',url,str(e))
 package.write_text(json.dumps(dict(base=base,items=items)))
 with open(os.environ['GITHUB_OUTPUT'],'a') as f:f.write('has_patches='+str(bool(items)).lower()+'\nbase_sha='+base+'\n')
elif mode=='test':
 data=json.loads(package.read_text());base=data['base'];assert cmd('git','rev-parse','HEAD')==base
 results=[]
 for item in data['items']:
  with tempfile.TemporaryDirectory() as d:
   root=pathlib.Path(d);subprocess.run(['git','clone','--quiet','--no-hardlinks','.',d],check=True);subprocess.run(['git','-C',d,'checkout','--detach',base],check=True)
   with tempfile.TemporaryDirectory() as td:
    trusted=pathlib.Path(td)
    shutil.copyfile('tests/app-ui.test.mjs',trusted/'app-ui.test.mjs')
    shutil.copyfile('autopilot/run-isolated.mjs',trusted/'run-isolated.mjs')
    try:
     apply(root,base,item['edits'],item['hash'])
     shutil.rmtree(root/'.git')
     code,log=run(root,trusted)
     ok=code==0
    except Exception as e:ok=False;log=type(e).__name__+': '+str(e)
    results.append(dict(hash=item['hash'],package_sha256=item['hash'],base_sha=base,sandbox_mode=MODE,status='passed' if ok else 'failed',ok=ok,log=log[-3500:]))
 report.write_text(json.dumps(dict(base=base,results=results)))
elif mode=='publish':
 data=json.loads(package.read_text());base=data['base'];assert cmd('git','rev-parse','HEAD')==base
 if data['items']:
  r=json.loads(report.read_text());assert r['base']==base
  for item in data['items']:
   p=item['p'];h=digest(base,item['edits']);assert h==item['hash'];result=next(x for x in r['results'] if x['hash']==h)
   if not approved(result,base,h):feedback(p,'rejected',item['url'],result['log']);continue
   b=branch(p);cmd('git','checkout','--detach',base);apply('.',base,item['edits'],h)
   cmd('git','add','--',*[e['path'] for e in item['edits']]);cmd('git','-c','user.name=VERTICE bot','-c','user.email=bot@users.noreply.github.com','commit','-m','Proposal '+p['proposal_id'])
   cmd('git','push','origin','HEAD:refs/heads/'+b)
   prs=json.loads(cmd('gh','pr','list','--head',b,'--base','main','--json','url'))
   url=prs[0]['url'] if prs else cmd('gh','pr','create','--head',b,'--base','main','--title','AUTOPILOT '+p['proposal_id'],'--body',json.dumps(p)+'\n'+result['log'])
   feedback(p,'validated',url,result['log'])
 for p in request('/proposals')['proposals']:
  if p['status']!='validated':continue
  url=p.get('github_ref','')
  if not re.fullmatch(r'https://github.com/Doominguera/VERTICE/pull/[0-9]+',url):continue
  pr=json.loads(cmd('gh','pr','view',url,'--json','state,baseRefName,headRefName,mergeCommit'))
  if pr['state']=='MERGED' and pr['baseRefName']=='main' and pr['headRefName']==branch(p) and pr['mergeCommit']:feedback(p,'applied',url,'Merge SHA: '+pr['mergeCommit']['oid'])
