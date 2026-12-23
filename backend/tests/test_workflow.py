import unittest
from unittest.mock import patch,Mock
from fastapi.testclient import TestClient
from backend.main import app
from backend.workflow import WorkflowRequest, WorkflowPlan, WorkflowStep, rule_plan, run_workflow,llm_plan
from backend.bridge import workflow_demo_snapshot
from copy import deepcopy

PROMPT='删除重复样本，筛选年龄大于 40 岁的记录，按疾病状态分组统计，并绘制柱状图'
def data():
    s=workflow_demo_snapshot();sh=s['sheets'][s['sheetOrder'][0]]
    return [[v['v'] for v in row.values()] for row in sh['cellData'].values()]
def req(instruction=PROMPT,**kw):
    return WorkflowRequest(**(dict(instruction=instruction,selection='A1:D11',rows=100,columns=26,values=data())|kw))

class TestWorkflow(unittest.TestCase):
    @patch('backend.workflow.llm_plan',side_effect=AssertionError('model should not run'))
    def test_exact_example(self,mock):
        q=req();old=deepcopy(q.values);r=run_workflow(q)
        self.assertEqual(q.values,old);self.assertEqual(r['source'],'rules');self.assertEqual(r['original_rows'],10)
        self.assertEqual(r['final_rows'],6);self.assertEqual([x['after'] for x in r['logs']],[9,6,6])
        self.assertEqual(r['analyses'][0]['table'],[['疾病状态','样本数'],['病例',4],['健康',2]])
        self.assertEqual(r['analyses'][0]['chart']['points'],[['病例',4],['健康',2]])
    def test_group_and_multiple_analyses(self):
        r=run_workflow(req('删除重复记录，筛选 年龄 > 40，按 疾病状态 分组统计 指标值 的均值，计算 年龄 与 指标值 的 Spearman 相关'))
        self.assertEqual(len(r['analyses']),2)
        self.assertEqual(r['analyses'][0]['table'][1][1:3],[4,4])
        self.assertAlmostEqual(r['analyses'][0]['table'][1][4],(.64+.81+.92+.75)/4)
        self.assertEqual(r['analyses'][1]['table'][1][3],6)
    def test_zero_filter(self):
        r=run_workflow(req('筛选 年龄 > 100'))
        self.assertEqual(r['final_rows'],0);self.assertEqual(r['data'],[data()[0]])
    def test_empty_filter_then_analysis_stops(self):
        with self.assertRaisesRegex(ValueError,'第 2 步'):
            run_workflow(req('筛选 年龄 > 100，按 疾病状态 分组统计'))
    def test_no_cleaning_after_analytics(self):
        with self.assertRaisesRegex(ValueError,'清洗步骤必须'):
            run_workflow(req('描述性统计，删除重复记录'))
    def test_no_partial_rule_plan(self):
        for p in ['删除重复记录，发送邮件','筛选 年龄 > 40 或 20','筛选 年龄 = 40 或 20','绘制柱状图']:
            self.assertIsNone(rule_plan(p))
    def test_non_a1_and_headerless(self):
        r=run_workflow(req('筛选 D > 40，按 E 分组统计',selection='C4:F14'))
        self.assertEqual(r['final_rows'],7)
        r=run_workflow(req('筛选 B > 40，按 C 分组统计',selection='A1:D10',header=False,values=data()[1:]))
        self.assertEqual(r['final_rows'],7);self.assertEqual(len(r['data']),7)
    def test_malformed_model_plan(self):
        with self.assertRaises(ValueError):WorkflowPlan.model_validate({'steps':[{'action':'exec','code':'x'}]})
        with self.assertRaises(ValueError):WorkflowPlan(steps=[WorkflowStep(action='trim')]*9)
    @patch('backend.workflow.llm_plan')
    def test_model_validated_execution(self,mock):
        mock.return_value=WorkflowPlan(steps=[WorkflowStep(action='filter',column='B',comparator='gt',value=50),WorkflowStep(action='group_count',x='C')])
        r=run_workflow(req('把年纪大的样本分组'));self.assertEqual(r['source'],'llm');self.assertEqual(r['final_rows'],3)
        mock.return_value=WorkflowPlan(steps=[WorkflowStep(action='filter',column='Z',comparator='gt',value=50)])
        with self.assertRaisesRegex(ValueError,'第 1 步'):run_workflow(req('把年纪大的样本分组'))
    @patch('backend.workflow.model_status',return_value={'installed':True})
    @patch('backend.workflow.httpx.Client')
    def test_model_only_receives_headers(self,client,status):
        client.return_value.__enter__.return_value.post.return_value.json.return_value={'message':{'content':'{"steps":[{"action":"group_count","x":"C"}]}' }}
        r=llm_plan(req('复杂指令'),[{'column':'C','header':'疾病状态'}])
        self.assertEqual(r.steps[0].action,'group_count')
        sent=client.return_value.__enter__.return_value.post.call_args.kwargs['json']['messages'][-1]['content']
        self.assertIn('疾病状态',sent);self.assertNotIn('S001',sent);self.assertNotIn('0.31',sent)
    def test_api(self):
        client=TestClient(app)
        res=client.post('/api/workflow/preview',json=req().model_dump())
        self.assertEqual(res.status_code,200);self.assertEqual(res.json()['final_rows'],6)
        self.assertEqual(client.get('/api/workbooks/workflow-demo').status_code,200)
