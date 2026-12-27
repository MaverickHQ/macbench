import unittest


class Matrix(unittest.TestCase):
    def test_controls(self):
        from macbench.readiness import matrix, PAIRS
        gib=2**30
        host=dict(available=20*gib,disk=20*gib,ac=True,pressure='normal',idle=True,
                  isolated=True,cleanup=True)
        profiles=[dict(model=m,harness=h,checkpoint=m+'-fixture',revision='r2',licence='fixture',
                       conversion='test',version='test',context=8192,required=4096,
                       supported=True,overhead=2*gib,weights=18*gib,controls='a'*64)
                  for m,h in PAIRS]
        def review(**change):
            return matrix(profiles,dict(host,**change))
        self.assertTrue(all(r['eligible'] for r in review()))
        for key in host:
            self.assertFalse(any(r['eligible'] for r in review(**{key:None})))
        for change in [dict(available=20*gib-1),dict(disk=gib),dict(idle=False),dict(pressure='high')]:
            self.assertFalse(any(r['eligible'] for r in review(**change)))
        for key,value in [('licence',''),('weights',True),('context',1),('supported',False),
                          ('revision','other'),('controls','b'*64),('checkpoint','other')]:
            saved=profiles[3][key]
            profiles[3][key]=value
            self.assertFalse(review()[3]['eligible'])
            profiles[3][key]=saved
