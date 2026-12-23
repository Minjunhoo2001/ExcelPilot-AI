import unittest
from backend.analysis import AnalysisRequest, analyze
from backend.main import app
from fastapi.testclient import TestClient

V=[['group','x','y'],['A',1,2],['A','2',4],['B',3,6],['B',None,8],['B','bad',None]]
def req(action,**kw):
    return AnalysisRequest(**(dict(selection='A1:C6',rows=100,columns=26,values=V,action=action)|kw))
class TestAnalysis(unittest.TestCase):
    def test_describe(self):
        a=analyze(req('describe',x='B'))['table'][1]
        self.assertEqual(a[:4],['x',3,1,1]);self.assertEqual(a[4:],[2,1,1,1.5,2,2.5,3])
    def test_group(self):
        r=analyze(req('group',x='A',y='B'))
        self.assertEqual(r['table'][1:], [['A',2,2,3,1.5,1.5],['B',3,1,3,3,3]])
    def test_correlations(self):
        for a in ['pearson','spearman']:
            self.assertAlmostEqual(analyze(req(a,x='B',y='C'))['table'][1][4],1)
    def test_exact_user_screenshot(self):
        v=[['产品','月份','销量','单价','收入'],['Notebook','1月',120,25,3000],['Pen','1月',85,30,2550],['Folder','1月',160,20,3200],['Notebook','2月',140,25,3500],['Pen','2月',92,30,2760],['Folder','2月',180,20,3600]]
        r=analyze(req('spearman',selection='A1:E7',values=v,x='D2:D7',y='C2:C7'))
        row=r['table'][1]
        self.assertEqual(row[:4],['Spearman','单价','销量',6])
        self.assertAlmostEqual(row[4],-0.9561828874675149)
        self.assertAlmostEqual(row[5],16/720)
        self.assertEqual(row[6],0)
    def test_ranges_must_match_rows(self):
        for x,y in [('B2:B4','C3:C5'),('B2:B6','C2:C5'),('B2:C6','C2:C6'),('B2:B7','C2:C7')]:
            with self.subTest(x=x,y=y),self.assertRaises(ValueError):
                analyze(req('pearson',x=x,y=y))
    def test_range_with_column_uses_same_rows(self):
        r=analyze(req('pearson',x='$B$3:$B$5',y='y'))['table'][1]
        self.assertEqual(r[3],2);self.assertEqual(r[6],1);self.assertEqual(r[8],'3:5');self.assertIsNone(r[5])
    def test_inclusive_header_and_offset(self):
        v=[['x','y'],[1,2],[2,None],[3,6]]
        r=analyze(req('spearman',selection='D5:E8',values=v,x='D5:D8',y='E6:E8'))['table'][1]
        self.assertEqual(r[3],2);self.assertEqual(r[6],1)
    def test_blank_pair_not_shifted(self):
        v=[['x','y'],[1,1],[None,100],[2,2],[100,None],[3,3]]
        r=analyze(req('spearman',selection='A1:B6',values=v,x='A2:A6',y='B2:B6'))['table'][1]
        self.assertEqual(r[3],3);self.assertAlmostEqual(r[4],1);self.assertAlmostEqual(r[5],1/3);self.assertEqual(r[6],2)
    def test_constant_and_pearson_p(self):
        from scipy.stats import pearsonr,spearmanr
        v=[['x','y']]+[[i,(i*i)%17] for i in range(1,15)]
        for action,ref in [('pearson',pearsonr),('spearman',spearmanr)]:
            row=analyze(req(action,selection='A1:B15',values=v,x='A',y='B'))['table'][1]
            expected=ref(*zip(*v[1:]));self.assertAlmostEqual(row[4],expected.statistic);self.assertAlmostEqual(row[5],expected.pvalue)
        v=[['x','y'],[1,2],[1,3],[1,4]]
        row=analyze(req('spearman',selection='A1:B4',values=v,x='A',y='B'))['table'][1]
        self.assertIsNone(row[4]);self.assertIsNone(row[5])
    def test_describe_partial_range(self):
        r=analyze(req('describe',x='B3:B4'))['table'][1]
        self.assertEqual(r[:4],['x',2,0,0]);self.assertEqual(r[4],2.5)
    def test_histogram(self):
        self.assertEqual(sum(r[-1] for r in analyze(req('histogram',x='B'))['table'][1:]),3)
    def test_scatter(self):
        self.assertEqual(analyze(req('scatter',x='B',y='C'))['table'][1:],[[1,2],[2,4],[3,6]])
    def test_invalid(self):
        with self.assertRaises(ValueError):analyze(req('group',x='Z',y='B'))
    def test_api(self):
        r=TestClient(app).post('/api/analysis/run',json=req('describe').model_dump())
        self.assertEqual(r.status_code,200)
