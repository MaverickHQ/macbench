import unittest
from macbench.protocol import Problem,digest


class Comparison(unittest.TestCase):
    def test_cache(self):
        from macbench.measure import cache, Usage
        def sample(*values):
            return cache('unloaded','cold',list(values))['observed']
        self.assertEqual(sample((480,431)),'reused')
        self.assertEqual(sample((480,0)),'cold')
        for values in [(),((480,False),),((480,481),),((0,0),),((480,0),(480,1)),((480,None),)]:
            self.assertNotEqual(sample(*values),'cold')
        stream=Usage()
        stream.feed(b'data: {"usage":{"prompt_tokens":480,"prompt_tok')
        stream.feed(b'ens_details":{"cached_tokens":431},"completion_tokens":390}}\n')
        self.assertEqual(stream.finish(),(480,431,390))

    def test_pair(self):
        from macbench.measure import compare, snapshot
        from macbench.planner import pilot_plan
        plan=pilot_plan()['plan']
        e=dict(started=True,terminal='timeout',elapsed=1200,cleanup='verified',
               residency='unloaded',reuse=[(480,0)])
        left=snapshot('one',plan,e,'timeout')
        right=snapshot('two',plan,dict(e,elapsed=1100),'ungraded')
        def pair():
            return compare(right,left,digest(left),'harness')
        self.assertEqual(compare(right)['status'],'no verified baseline')
        self.assertNotEqual(pair()['status'],'matched')
        left['controls']['harness']='other'
        self.assertEqual(pair()['delta']['elapsed'],-100)
        self.assertIsNone(pair()['delta']['first_edit'])
        for key in left['controls']:
            if key!='harness':
                with self.subTest(key=key):
                    old=left['controls'][key]
                    left['controls'][key]=None
                    self.assertIn(key,pair()['mismatches'])
                    self.assertEqual(pair()['delta'],{})
                    left['controls'][key]=old
        with self.assertRaises(Problem):
            compare(left,left,digest(left),'model')
        with self.assertRaises(Problem):
            compare(right,left,'0'*64,'model')
