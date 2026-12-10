import pathlib,subprocess,tempfile,os
MODE='docker-readonly-nonet'
IMAGE='node:22-alpine@sha256:2dcba0c1231f6aeb65339ab6c76a46f4c1e5f697de5a48243abdcbf50edbc498'
def run(root,trusted):
    root=pathlib.Path(root).resolve();trusted=pathlib.Path(trusted).resolve()
    args=['docker','run','--rm','--network=none','--read-only','--cap-drop=ALL','--security-opt=no-new-privileges','--user','65534:65534','--pids-limit=64','--memory=256m','--cpus=1','--mount',f'type=bind,src={root},dst=/work,readonly','--mount',f'type=bind,src={trusted},dst=/trusted-tests,readonly','--workdir','/work',IMAGE,'node','/trusted-tests/run-isolated.mjs']
    root.chmod(0o755);trusted.chmod(0o755)
    with tempfile.TemporaryFile() as out:
        r=subprocess.run(args,stdout=out,stderr=subprocess.STDOUT,timeout=60)
        out.seek(0);log=out.read(3500).decode('utf8','replace')
    return r.returncode,''.join(c for c in log if c in '\n\t' or 32<=ord(c)<127)
