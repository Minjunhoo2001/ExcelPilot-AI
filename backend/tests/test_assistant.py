import unittest
import json
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.main import app
from backend.assistant import route, AssistantRequest, route_model
from backend.agent import AgentRequest,plan
from backend.workflow import WorkflowRequest,run_workflow
from backend.tests.test_regression import V
from backend.tests.test_report import PROMPT

def req(text,**kw):
    return AssistantRequest(**(dict(instruction=text,selection='E9',sheet_name='测试',rows=300,columns=26,headers=['产品','月份','销量','单价','收入'])|kw))

class TestAssistant(unittest.TestCase):
    @patch('backend.assistant.route_model',side_effect=AssertionError('must not use router model'))
    def test_formula_and_explicit_target(self,mock):
        r=route(req('计算 E2:E7 的总收入，写入 E9',selection='A1'))
        self.assertEqual((r['kind'],r['target']),('formula','E9'))
        f=plan(AgentRequest(mode='generate',instruction=r['instruction'],selection=r['target'],sheet_name='测试',rows=300,columns=26))
        self.assertEqual(f['formulas'],[['=SUM(E2:E7)']])
        self.assertEqual(route(req('用销量乘以单价计算收入',selection='E2:E7'))['kind'],'formula')
    def test_destination_conflict(self):
        with self.assertRaises(ValueError):route(req('计算 E2:E7 的总收入，写入 E9',target='F9'))
        with self.assertRaises(ValueError):route(req('解释 E9 的公式',target='F9'))
    @patch('backend.assistant.route_model',side_effect=AssertionError('must use rules'))
    def test_threshold_natural(self,mock):
        r=route(req('把age大于40岁的样本单独显示'))
        self.assertEqual(r['kind'],'workflow')
        q=WorkflowRequest(instruction=r['instruction'],selection='A1:H241',rows=300,columns=26,values=V)
        result=run_workflow(q)
        self.assertEqual(result['final_rows'],sum(isinstance(row[2],(int,float)) and row[2]>40 for row in V[1:]))
        self.assertTrue(all(row[2]>40 for row in result['data'][1:]))
    def test_explicit_data_range(self):
        r=route(req('在 A1:H241 中筛选 age 大于 40 的样本并单独显示'))
        self.assertEqual((r['kind'],r['data_selection']),('workflow','A1:H241'))
        self.assertEqual(r['instruction'],'筛选 age 大于 40')
    def test_full_row_select(self):
        r=route(req('筛选 年龄 > 40',selection='1:241'))
        self.assertEqual(r['kind'],'workflow')
    @patch('backend.assistant.route_model',side_effect=AssertionError('must use rules'))
    def test_group_and_report(self,mock):
        self.assertEqual(route(req('按 disease 统计样本数'))['instruction'],'按 disease 分组统计')
        r=route(req(PROMPT+'，并生成科研报告'))
        self.assertTrue(r['report'])
        result=run_workflow(WorkflowRequest(instruction=r['instruction'],selection='A1:H241',rows=300,columns=26,values=V))
        self.assertEqual(len(result['analyses']),4)
        self.assertEqual(len(result['report']['sections']),4)
        r=route(req('生成科研报告'))
        self.assertTrue(r['report']);self.assertEqual(r['instruction'],'描述性统计')
        self.assertIn('描述性统计',r['message'])
    def test_explain_target(self):
        r=route(req('解释 E9 的公式',selection='A1'))
        self.assertEqual((r['kind'],r['target']),('explain','E9'))
    def test_mixed_task_rejected(self):
        r=route(req('筛选 age 大于 40，生成公式写入 E9'))
        self.assertEqual(r['kind'],'clarify')
    def test_continuous_formula_context(self):
        r=route(req('改成平均值',history=[{'instruction':'计算 E2:E7 的和','selection':'E9','formula':'=SUM(E2:E7)','status':'preview'}]))
        self.assertEqual(r['kind'],'formula')
    @patch('backend.assistant.model_status',return_value={'installed':False})
    def test_unknown_offline(self,mock):
        self.assertEqual(route(req('做个东西'))['kind'],'clarify')
    @patch('backend.assistant.model_status',return_value={'installed':True})
    @patch('backend.assistant.httpx.Client')
    def test_llm_metadata_only(self,client,status):
        post=client.return_value.__enter__.return_value.post
        post.return_value.json.return_value={'message':{'content':'{"kind":"workflow","message":""}'}}
        q=req('归纳一下这些记录')
        r=route(q)
        self.assertEqual((r['kind'],r['source']),('workflow','llm'))
        user=json.loads(post.call_args.kwargs['json']['messages'][-1]['content'])
        self.assertEqual(set(user),{'instruction','target','selection','headers'})
        self.assertEqual(user['instruction'],q.instruction)
        post.return_value.json.return_value={'message':{'content':'{"kind":"exec","message":"bad"}'}}
        with self.assertRaises(ValueError):route(q)
    def test_api(self):
        c=TestClient(app)
        r=c.post('/api/assistant/route',json=req('描述性统计').model_dump())
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()['kind'],'workflow')
        r=c.post('/api/assistant/route',json=req('计算 E2:E7 的总收入，写入 E9',target='F9').model_dump())
        self.assertEqual(r.status_code,400)
