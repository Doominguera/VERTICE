import tempfile,pathlib,unittest
from patch_engine import apply,digest
class Tests(unittest.TestCase):
 def test_patch(self):
    with tempfile.TemporaryDirectory() as d:
      p=pathlib.Path(d);(p/'index.html').write_text('old')
      b='a'*40;e=[dict(path='index.html',before='old',after='new')];h=digest(b,e)
      for base,hash in [('b'*40,h),(b,'0'*64)]:
       with self.assertRaises(ValueError): apply(p,base,e,hash)
      apply(p,b,e,h);self.assertEqual((p/'index.html').read_text(),'new')
      with self.assertRaises(ValueError): apply(p,b,e,h)
      (p/'src').symlink_to(p,target_is_directory=True)
      s=[dict(path='src/index.html',before='new',after='x')]
      with self.assertRaises(ValueError): apply(p,b,s,digest(b,s))
      for path in ['../index.html','.github/x.js','autopilot/x.js','src/../x.js']:
       with self.assertRaises(ValueError): digest(b,[dict(path=path,before='x',after='y')])
      for edits in [e*6,[dict(path='index.html',before='x',after='x'*16001)]]:
       with self.assertRaises(ValueError): digest(b,edits)
if __name__=='__main__': unittest.main()
