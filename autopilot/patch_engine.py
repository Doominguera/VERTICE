import hashlib,json,pathlib,re,stat
def validate(edits):
    if not isinstance(edits,list) or not 1<=len(edits)<=5 or len(json.dumps(edits,ensure_ascii=False,separators=(',',':')).encode())>16000: raise ValueError('edit limits')
    for e in edits:
        if not isinstance(e,dict) or set(e)!= {'path','before','after'} or not all(isinstance(v,str) for v in e.values()): raise ValueError('edit shape')
        p=e['path']
        if not re.fullmatch(r'index\.html|(?:src|assets|tests)/[A-Za-z0-9_/-]+\.(?:js|mjs|css|html|txt)',p) or '..' in p or '//' in p or re.search('secret|credential|token|config|password',p,re.I) or not e['before']: raise ValueError('edit allowlist')
def digest(base,edits):
    validate(edits)
    if not re.fullmatch('[a-f0-9]{40}',base): raise ValueError('base sha')
    return hashlib.sha256(json.dumps([base,edits],sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
def apply(root,base,edits,expected):
    if digest(base,edits)!=expected: raise ValueError('package hash')
    root=pathlib.Path(root)
    pending={}
    for e in edits:
        p=root
        for segment in e['path'].split('/'):
            p=p/segment
            if stat.S_ISLNK(p.lstat().st_mode): raise ValueError('symlink')
        if not p.is_file() or p.stat().st_size>1000000: raise ValueError('file limit')
        s=pending.get(p,p.read_bytes().decode('utf8'))
        if s.count(e['before'])!=1: raise ValueError('before mismatch')
        pending[p]=s.replace(e['before'],e['after'],1)
    for p,s in pending.items(): p.write_bytes(s.encode())
