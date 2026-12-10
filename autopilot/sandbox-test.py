import pathlib,tempfile,shutil
from sandbox_runner import run,IMAGE
import re
assert re.fullmatch(r'node:22-alpine@sha256:[0-9a-f]{64}',IMAGE)
print('PASS: immutable Docker image digest configured')
with tempfile.TemporaryDirectory() as d,tempfile.TemporaryDirectory() as t:
 root=pathlib.Path(d);trusted=pathlib.Path(t)
 shutil.copyfile('index.html',root/'index.html')
 shutil.copyfile('tests/app-ui.test.mjs',trusted/'app-ui.test.mjs')
 shutil.copyfile('autopilot/run-isolated.mjs',trusted/'run-isolated.mjs')
 code,log=run(root,trusted);assert code==0,log;print(log)
 assert not (root/'.sandbox-probe').exists() and not (trusted/'.sandbox-probe').exists()
 (root/'src').mkdir();(root/'src/bad.js').write_text('const =')
 code,log=run(root,trusted);assert code!=0
 (root/'src/bad.js').unlink();(root/'index.html').write_text('broken')
 code,log=run(root,trusted);assert code!=0
 print('PASS: Docker read-only sandbox accepts baseline and rejects syntax and P0 failures')
