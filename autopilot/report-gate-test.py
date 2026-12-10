import unittest
from report_gate import approved
class Gate(unittest.TestCase):
 def test_gate(self):
  b='a'*40;h='b'*64
  r=dict(base_sha=b,package_sha256=h,hash=h,sandbox_mode='docker-readonly-nonet',status='passed',ok=True)
  self.assertTrue(approved(r,b,h))
  for k in ('base_sha','package_sha256','hash','sandbox_mode'):
   with self.assertRaises(ValueError):approved(dict(r,**{k:'wrong'}),b,h)
  for k,v in [('ok',False),('ok',1),('status','failed')]:self.assertFalse(approved(dict(r,**{k:v}),b,h))
  print('PASS: report gate rejects tampered base hash mode status and ok')
if __name__=='__main__':unittest.main()
