import unittest
from unittest.mock import patch
from backend.agent import AgentRequest,plan,deterministic_proposal

class TestContext(unittest.TestCase):
    def req(self,**extra):
        return AgentRequest(**(dict(mode='generate',instruction='改成平均值',sheet_name='销售明细',selection='E9',rows=100,columns=26,history=[dict(instruction='计算 E2:E7 的总收入',selection='E9',formula='=SUM(E2:E7)',status='preview')])|extra))
    @patch('backend.agent.call_model',side_effect=AssertionError('no inference required'))
    def test_followup(self,model):
        r=plan(self.req());self.assertEqual(r['formulas'],[['=AVERAGE(E2:E7)']]);self.assertEqual(r['source'],'rules')
    def test_other_target_or_no_history(self):
        self.assertIsNone(deterministic_proposal(self.req(selection='F9')))
        self.assertIsNone(deterministic_proposal(self.req(history=[])))
    def test_direct_instruction_wins(self):
        self.assertEqual(plan(self.req(instruction='求 C2:C7 的最大值'))['formulas'],[['=MAX(C2:C7)']])
