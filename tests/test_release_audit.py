import tempfile, unittest
from pathlib import Path
from release_audit import inspect
from dashboard import run
class ReleaseTests(unittest.TestCase):
    def test_link_graph(self):
        r=run({'files':[{'path':'index.html','html':'<a href="docs/">Docs</a><a href="missing.html">Missing</a>'},{'path':'docs/index.html','html':'<a href="/#missing">Home</a>'}]})
        self.assertEqual(r['links'],2); self.assertIn('unresolved-html-link',{f['rule'] for f in r['findings']}); self.assertIn('unresolved-fragment',{f['rule'] for f in r['findings']})
    def test_baseline(self):
        files=[{'path':'index.html','html':'<h1>Page</h1>'}]; a=run({'files':files}); b=run({'files':files,'baseline':a}); self.assertEqual(b['new_count'],0); self.assertEqual(b['resolved_count'],0)
    def test_resolved(self):
        a=run({'files':[{'path':'index.html','html':'<h1>X</h1>'}]}); b=run({'files':[{'path':'index.html','html':'<title>Good</title><h1>X</h1>'}],'baseline':a}); self.assertGreater(b['resolved_count'],0)
    def test_unsafe_path(self):
        for p in ['../x.html','/x.html','C:/x.html','a\\x.html']:
            with self.subTest(p=p),self.assertRaises(ValueError): run({'files':[{'path':p,'html':'x'}]})
    def test_duplicate_id(self):
        r=run({'files':[{'path':'index.html','html':'<div id="a"></div><div id="a"></div>'}]}); self.assertIn('duplicate-id',{f['rule'] for f in r['findings']})
    def test_duplicate_body(self):
        text=' '.join(['hello']*31); r=run({'files':[{'path':'index.html','html':text},{'path':'other.html','html':text}]}); self.assertEqual(sum(f['rule']=='identical-visible-text' for f in r['findings']),2)
    def test_empty(self):
        with self.assertRaises(ValueError): run({'files':[]})
