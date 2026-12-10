import tempfile, unittest
from pathlib import Path
from searchready import audit
class Tests(unittest.TestCase):
    def run_audit(self,*html):
        with tempfile.TemporaryDirectory() as d:
            for i,h in enumerate(html): (Path(d)/f'{i}.html').write_text(h,encoding='utf8')
            return audit(d)
    def test_good(self):
        r=self.run_audit('<html lang="en"><title>Example</title><meta name="description" content="Useful"><link rel="canonical" href="https://example.com/"><h1>Welcome</h1><img alt=""><script type="application/ld+json">{"@type":"Person"}</script><meta property="og:title" content="Example"><meta property="og:description" content="Useful">')
        self.assertEqual(r['findings'],[])
    def test_duplicate(self):
        r=self.run_audit('<title>X</title>','<title>x</title>'); self.assertEqual(sum(f['rule']=='duplicate-title' for f in r['findings']),2)
    def test_noindex(self): self.assertIn('noindex',[f['rule'] for f in self.run_audit('<meta name="robots" content="none">')['findings']])
    def test_invalid_schema(self): self.assertIn('invalid-jsonld',[f['rule'] for f in self.run_audit('<script type="application/ld+json">{</script>')['findings']])
    def test_empty(self): self.assertEqual(self.run_audit()['pages'],0)
    def test_relative_canonical(self): self.assertIn('canonical-not-absolute',[f['rule'] for f in self.run_audit('<link rel="canonical" href="/">')['findings']])
if __name__=='__main__': unittest.main()
