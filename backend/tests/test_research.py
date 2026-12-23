import unittest
from scipy import stats
from fastapi.testclient import TestClient
from backend.main import app
from backend.research import ResearchRequest,analyze_research
from backend.workflow import WorkflowRequest,run_workflow
V=[['group','age','sex','score','follow'],['A',20,'F',1,2],['A',22,'F',3,4],['A',25,'M',5,6],['A',None,'M',7,None],['B',40,'F',4,5],['B',42,'M',6,8],['B',45,'M',8,9],['B',48,None,10,12]]
def req(a,**kw):
    return ResearchRequest(**(dict(selection='A1:E9',rows=100,columns=26,values=V,action=a,x='A',y='B')|kw))
class TestResearch(unittest.TestCase):
    def test_independent_methods(self):
        a,b=[20,22,25],[40,42,45,48]
        for method,expected in [('welch',stats.ttest_ind(a,b,equal_var=False)),('mannwhitney',stats.mannwhitneyu(a,b,method='asymptotic')),('anova',stats.f_oneway(a,b)),('kruskal',stats.kruskal(a,b))]:
            row=analyze_research(req(method))['table'][1];self.assertEqual(row[1:3],[3,1]);self.assertAlmostEqual(row[7],expected.statistic);self.assertAlmostEqual(row[8],expected.pvalue)
    def test_paired(self):
        a,b=[1,3,5,4,6,8,10],[2,4,6,5,8,9,12]
        for m,ref in [('paired_t',stats.ttest_rel(a,b)),('wilcoxon',stats.wilcoxon(a,b))]:
            row=analyze_research(req(m,x='D',y='E'))['table'][1];self.assertEqual(row[3:5],[7,1]);self.assertAlmostEqual(row[5],ref.statistic);self.assertAlmostEqual(row[6],ref.pvalue)
    def test_categorical(self):
        for method,expected in [('chi2',stats.chi2_contingency([[2,2],[1,2]],correction=False)),('fisher',stats.fisher_exact([[2,2],[1,2]]))]:
            row=analyze_research(req(method,y='C'))['table'][1];self.assertAlmostEqual(row[-2],expected.pvalue)
    def test_table1_missing_percent(self):
        r=analyze_research(req('table1',continuous=['B','D'],categorical=['C'],summary='mean'))['table']
        self.assertEqual(r[2][2:5],[1,1,0]);self.assertEqual(r[5][2:5],['3 (42.9%)','2 (50.0%)','1 (33.3%)']);self.assertAlmostEqual(r[5][-2],stats.fisher_exact([[2,2],[1,2]]).pvalue)
        self.assertEqual(r[-1][2:5],[1,0,1])
    def test_boxplot(self):
        v=analyze_research(req('boxplot'))['chart'];self.assertEqual(v['kind'],'box');self.assertEqual(v['boxes'][0]['median'],22)
    def test_heatmap(self):
        v=analyze_research(req('heatmap',continuous=['B','D','E']))['chart'];self.assertEqual(v['counts'][0][2],7);self.assertAlmostEqual(v['matrix'][0][0],1);self.assertEqual(v['matrix'][0][2],v['matrix'][2][0])
    def test_sparse_non2x2(self):
        v=[['g','c'],['a','x'],['a','y'],['b','x'],['b','z']]
        r=analyze_research(req('table1',selection='A1:B5',values=v,categorical=['B']))['table']
        self.assertIsNone(r[1][-2]);self.assertIn('暂不',r[1][-1])
        with self.assertRaises(ValueError):analyze_research(req('fisher',selection='A1:B5',values=v))
    def test_degenerate(self):
        v=[['g','v'],['a',1],['a',1],['b',2],['b',2]]
        r=analyze_research(req('welch',selection='A1:B5',values=v))['table'][1];self.assertIsNone(r[8])
    def test_workflow(self):
        q=WorkflowRequest(selection='A1:E9',rows=100,columns=26,values=V,instruction='按 group 生成 Table 1 连续 age|score 分类 sex')
        r=run_workflow(q);self.assertEqual(r['source'],'rules');self.assertEqual(r['analyses'][0]['table'][0][0],'变量')
        q.instruction='按 group 对 age 做 Mann-Whitney U';self.assertEqual(run_workflow(q)['source'],'rules')
    def test_api(self):
        r=TestClient(app).post('/api/research/run',json=req('table1',continuous=['B'],categorical=['C']).model_dump());self.assertEqual(r.status_code,200)
