import unittest
import json
from copy import deepcopy
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.main import app
from backend.report import OrganizeRequest, organize_report, table_block, fmt
from backend.workflow import WorkflowRequest, run_workflow
from backend.tests.test_regression import V

PROMPT='按 disease 生成 Table 1 连续 age|OMWI 分类 gender，Logistic 回归 结局 disease 事件 case 连续 OMWI|age 分类 gender=F，ROC 结局 disease 阳性 case 评分 OMWI 方向 高 阈值 Youden，KM 生存分析 状态 event 事件 1 时间 followup 分组 disease'
def req(prompt=PROMPT):
    return WorkflowRequest(instruction=prompt,selection='A1:H241',rows=300,columns=26,values=deepcopy(V))

class TestReport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.q=req();cls.old=deepcopy(cls.q.values);cls.result=run_workflow(cls.q);cls.report=cls.result['report']
    def test_executed_workflow(self):
        r=self.result;report=self.report
        self.assertEqual(self.q.values,self.old)
        self.assertEqual(r['original_rows'],240)
        self.assertEqual(len(report['sections']),4)
        self.assertEqual([x['step'] for x in report['sections']],[1,2,3,4])
        self.assertEqual(len(report['methods']),4)
        self.assertEqual(len({x['ref'] for x in report['facts'][:5]}),5)
        self.assertEqual(report['default_ids'],[f['id'] for f in report['facts'][:6]])
    def test_exact_roc_and_km(self):
        _,_,roc,km=self.result['analyses']
        a=self.report['sections'][2];b=self.report['sections'][3]
        self.assertIn('AUC='+fmt(roc['chart']['auc']),a['narrative'][0])
        self.assertIn('TP='+str(roc['chart']['metrics']['tp']),a['narrative'][2])
        self.assertIn('P='+fmt(km['chart']['p'],True),b['narrative'][0])
        self.assertEqual(a['tables'][0]['rows'],[r[:3] for r in roc['table'][1:] if r[0] is not None])
        self.assertEqual(b['tables'][1]['rows'],[r[3:11] for r in km['table'][1:] if r[3] is not None])
    def test_exact_regression(self):
        a=self.result['analyses'][1];sec=self.report['sections'][1]
        self.assertEqual(sec['tables'][0]['rows'][1][4],a['table'][2][8])
        self.assertEqual(sec['tables'][0]['rows'][1][7],a['table'][2][11])
        self.assertIn('OR='+fmt(a['table'][2][8]),sec['narrative'][0])
    def test_clean_only(self):
        r=run_workflow(req('筛选 age > 40'))
        self.assertEqual(r['report']['sections'],[])
        self.assertIn('仅执行清洗',r['report']['limitations'][0])
    def test_table_limit(self):
        block=table_block('长表',['N'],[[i] for i in range(250)])
        self.assertEqual(block['total_rows'],250)
        self.assertEqual(len(block['rows']),100)
    @patch('backend.report.model_status',return_value={'installed':True})
    @patch('backend.report.httpx.Client')
    def test_model_only_selects_existing_facts(self,client,status):
        post=client.return_value.__enter__.return_value.post
        post.return_value.json.return_value={'message':{'content':'{"selected_ids":["F01","F03"]}'}}
        q=OrganizeRequest(title='报告',facts=self.report['facts'])
        self.assertEqual(organize_report(q)['selected_ids'],['F01','F03'])
        data=json.loads(post.call_args.kwargs['json']['messages'][-1]['content'])
        self.assertEqual(set(data),{'title','facts'})
        self.assertEqual(set(data['facts'][0]),{'id','text','ref'})
        for invalid in [['F99'],['F01','F01']]:
            post.return_value.json.return_value={'message':{'content':json.dumps({'selected_ids':invalid})}}
            with self.assertRaisesRegex(ValueError,'未知或重复'):organize_report(q)
        post.return_value.json.return_value={'message':{'content':'{"selected_ids":["F01"],"conclusion":"made up"}'}}
        with self.assertRaises(ValueError):organize_report(q)
    @patch('backend.report.model_status',return_value={'installed':False,'message':'未连接'})
    def test_api_and_unavailable(self,status):
        c=TestClient(app)
        r=c.post('/api/workflow/preview',json=self.q.model_dump())
        self.assertEqual(r.status_code,200);self.assertEqual(r.json()['report'],self.report)
        r=c.post('/api/report/organize',json={'title':'报告','facts':self.report['facts']})
        self.assertEqual(r.status_code,503)
