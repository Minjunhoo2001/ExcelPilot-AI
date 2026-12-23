import unittest
import numpy as np
from scipy import stats
from fastapi.testclient import TestClient
from backend.main import app
from backend.evaluation import EvaluationRequest,run_evaluation
from backend.workflow import WorkflowRequest,run_workflow
from backend.tests.test_regression import V as DEMO

V=[['status','score','time','group'],[1,.5,1,'A'],[0,.5,2,'A'],[1,.9,3,'A'],[0,.1,1,'B'],[1,.4,2,'B'],[0,.3,3,'B']]
def req(method='roc',**kw):
    return EvaluationRequest(**(dict(selection='A1:D7',rows=100,columns=26,values=V,method=method,outcome='A',event=1,score='B' if method=='roc' else '',time='C' if method=='km' else '',group='D' if method=='km' else '')|kw))
def metrics(res):return {r[0]:r[1] for r in res['table'][1:] if r[0] is not None and r[0]!='说明'}
class TestEvaluation(unittest.TestCase):
    def test_auc_ties_delong(self):
        a=np.array([.5,.9,.4]);b=np.array([.5,.1,.3]);K=(a[:,None]>b).astype(float)+.5*(a[:,None]==b)
        se=np.sqrt(K.mean(axis=1).var(ddof=1)/len(a)+K.mean(axis=0).var(ddof=1)/len(b))
        r=run_evaluation(req());m=metrics(r)
        self.assertAlmostEqual(m['AUC'],K.mean());self.assertAlmostEqual(m['DeLong SE'],se)
        self.assertAlmostEqual(m['95% CI 下限'],max(0,K.mean()-stats.norm.ppf(.975)*se))
        self.assertAlmostEqual(m['95% CI 上限'],min(1,K.mean()+stats.norm.ppf(.975)*se))
        self.assertAlmostEqual(np.trapezoid([x[1] for x in r['chart']['points']],[x[0] for x in r['chart']['points']]),K.mean())
        self.assertEqual(r['chart']['points'][0],[0,0]);self.assertEqual(r['chart']['points'][-1],[1,1])
    def test_direction_threshold_metrics(self):
        r=run_evaluation(req(threshold_mode='manual',threshold=.5));m=metrics(r)
        self.assertEqual([m[k] for k in ['TP','FP','TN','FN']],[2,1,2,1]);self.assertAlmostEqual(m['F1'],2/3)
        q=run_evaluation(req(direction='low',threshold_mode='manual',threshold=.4));z=metrics(q)
        self.assertEqual([z[k] for k in ['TP','FP','TN','FN']],[1,2,1,2]);self.assertAlmostEqual(m['AUC']+z['AUC'],1)
    def test_youden_and_all_negative(self):
        r=run_evaluation(req());m=metrics(r);self.assertEqual(m['阈值'],.4);self.assertAlmostEqual(m['Youden J'],2/3)
        v=[['y','s'],[1,0],[1,1],[0,2],[0,3]]
        r=run_evaluation(req(selection='A1:B5',values=v));m=metrics(r)
        self.assertIsNone(m['阈值']);self.assertEqual(m['TP'],0);self.assertIsNone(m['PPV / Precision']);self.assertEqual(m['AUC'],0)
    def test_missing_and_small_class(self):
        v=[['y','s'],[1,.9],[0,.3],[0,.2],[1,None],[None,.5],[0,'NA']]
        r=run_evaluation(req(selection='A1:B7',values=v));m=metrics(r)
        self.assertEqual(m['有效 N'],3);self.assertEqual(m['排除 N'],3);self.assertIsNone(m['95% CI 下限'])
        with self.assertRaisesRegex(ValueError,'两|同时|二分类'):run_evaluation(req(selection='A1:B4',values=[['y','s'],[1,.5],[0,None],[1,.6]]))
    def test_explicit_types_and_invalid(self):
        with self.assertRaises(ValueError):run_evaluation(req(event='1'))
        with self.assertRaises(ValueError):run_evaluation(req(score='A'))
        with self.assertRaises(ValueError):run_evaluation(req(threshold_mode='manual',threshold=None))
        with self.assertRaises(ValueError):run_evaluation(req(time='C'))
    def test_km_known_steps_and_ci(self):
        v=[['y','score','t','g'],[1,0,1,'A'],[0,0,2,'A'],[1,0,3,'A'],[0,0,4,'A']]
        r=run_evaluation(req('km',selection='A1:D5',values=v,group=''));c=r['chart']['curves'][0]
        self.assertEqual([x[:2] for x in c['points']],[[0,1],[1,.75],[2,.75],[3,.375],[4,.375]])
        self.assertEqual(c['median'],3);self.assertEqual(c['risk'],[4,4,3,2,1])
        s=.75;z=stats.norm.ppf(.975)*np.sqrt(1/12)/abs(np.log(s))
        self.assertAlmostEqual(c['points'][1][2],np.exp(-np.exp(np.log(-np.log(s))+z)))
        self.assertIsNone(r['chart']['p'])
    def test_ties_censor_before_removal(self):
        v=[['y','s','t','g'],[1,0,1,'A'],[0,0,1,'A'],[1,0,2,'A'],[0,0,3,'B'],[1,0,3,'B']]
        r=run_evaluation(req('km',selection='A1:D6',values=v));c=r['chart']['curves'][0]
        self.assertAlmostEqual(c['points'][1][1],2/3);self.assertEqual(c['points'][1][-1],1);self.assertEqual(c['points'][2][1],0);self.assertEqual(c['median'],2)
    def test_logrank_direct_risk_sets(self):
        # Independently compute the multigroup observed-minus-expected and covariance.
        v=[['y','s','t','g']]+[[int(i%3!=0),0,1+i%7,['A','B','C'][i%3]] for i in range(36)]
        # Ensure each group has distinct event/censor combinations.
        for i in range(1,len(v)):v[i][0]=int(i%4!=0)
        r=run_evaluation(req('km',selection='A1:D37',values=v));rows=v[1:]
        ov=np.zeros(3);ex=np.zeros(3);cov=np.zeros((3,3));groups=['A','B','C']
        # API group insertion order may differ, but chi-square invariant.
        for t in sorted({x[2] for x in rows if x[0]}):
            R=np.array([sum(x[2]>=t and x[3]==g for x in rows) for g in groups],float)
            D=np.array([sum(x[2]==t and x[0] and x[3]==g for x in rows) for g in groups],float)
            n=R.sum();d=D.sum();p=R/n;ov+=D;ex+=d*p
            if n>1:cov+=d*(n-d)/(n-1)*(np.diag(p)-np.outer(p,p))
        u=ov-ex;chi=float(u@np.linalg.pinv(cov)@u)
        self.assertAlmostEqual(r['chart']['chi2'],chi);self.assertAlmostEqual(r['chart']['p'],stats.chi2.sf(chi,2));self.assertEqual(r['chart']['df'],2)
    def test_km_no_events_group_and_missing(self):
        v=[['y','s','t','g'],[1,0,1,'A'],[0,0,2,'A'],[0,0,3,'B'],[0,0,4,'B'],[1,0,None,'B'],[0,0,2,None]]
        r=run_evaluation(req('km',values=v));c=r['chart']['curves'][1]
        self.assertEqual(c['events'],0);self.assertIsNone(c['median']);self.assertEqual(c['points'][-1][1],1)
        self.assertEqual(metrics(r)['排除 N'],2)
    def test_invalid_time_and_group(self):
        v=[row[:] for row in V];v[1][2]=0
        with self.assertRaisesRegex(ValueError,'正数'):run_evaluation(req('km',values=v))
        with self.assertRaisesRegex(ValueError,'不同列'):run_evaluation(req('km',group='A'))
    def test_all_events(self):
        v=[['y','s','t','g'],[1,0,1,'A'],[1,0,2,'B'],[1,0,3,'B']]
        r=run_evaluation(req('km',selection='A1:D4',values=v));self.assertEqual(r['chart']['n'],3)
    def test_workflow_and_api(self):
        common=dict(selection='A1:H241',rows=300,columns=26,values=DEMO)
        a=run_workflow(WorkflowRequest(**common,instruction='ROC 结局 disease 阳性 case 评分 OMWI 方向 高 阈值 Youden'))
        self.assertEqual(a['source'],'rules');self.assertEqual(a['analyses'][0]['chart']['kind'],'roc')
        b=run_workflow(WorkflowRequest(**common,instruction='KM 生存分析 状态 event 事件 1 时间 followup 分组 disease'))
        self.assertEqual(b['source'],'rules');self.assertEqual(b['analyses'][0]['chart']['kind'],'km')
        client=TestClient(app)
        for method in ['roc','km']:
            res=client.post('/api/evaluation/run',json=req(method).model_dump());self.assertEqual(res.status_code,200,res.text[:200])
        self.assertEqual(client.post('/api/evaluation/run',json=req(event='1').model_dump()).status_code,400)
    def test_large_score_performance_and_table_dimensions(self):
        n=3241;v=[['status','score','time','group']]+[[i%2,float(i%1000),float(i%900+1),str(i%3)] for i in range(n)]
        for method in ['roc','km']:
            r=run_evaluation(req(method,selection=f'A1:D{n+1}',rows=n+10,values=v));self.assertEqual(r['chart']['n'],n)
            self.assertTrue(all(len(x)==len(r['table'][0]) for x in r['table']))
