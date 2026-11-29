import tempfile,unittest
from pathlib import Path
from xc90.workspace import catalog,filter_rows,set_favorite,comparison,series,stats

class WorkspaceTests(unittest.TestCase):
    def test_catalog_and_favorites(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'research.sqlite3'; rows=catalog(p)
            self.assertEqual(len(rows),211);self.assertTrue(all(r['state']=='Observed / unresolved' for r in rows))
            t=filter_rows(rows,'D904','Transmission');self.assertTrue(t)
            key=t[0]['key'];set_favorite(p,key,True)
            self.assertEqual([r['key'] for r in filter_rows(catalog(p),favorites=True)],[key]);set_favorite(p,key,False)
            self.assertFalse(filter_rows(catalog(p),favorites=True))
    def test_replay_compare(self):
        rows=comparison('nov28_off','nov28_idle');r=next(r for r in rows if r['name']=='Engine speed')
        self.assertEqual(r['a']['last'],0);self.assertGreater(r['b']['last'],0);self.assertEqual(r['delta'],r['b']['last'])
        self.assertEqual(len(series('nov28_off')[('adapter supply','V')]),52)
        self.assertIsNone(stats([]))
    def test_filter_multi_word(self):
        with tempfile.TemporaryDirectory() as td:
            rows=catalog(Path(td)/'r.sqlite3');self.assertTrue(filter_rows(rows,'TCM D904'));self.assertFalse(filter_rows(rows,'ECM D904','Transmission'))
