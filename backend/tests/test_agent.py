import unittest
from unittest.mock import patch, Mock
from fastapi.testclient import TestClient
from backend.agent import AgentRequest, Proposal, expand_formula, model_status, call_model, deterministic_proposal, plan
from backend.main import app
import httpx

def req(**kw):
    return AgentRequest(**({"mode":"generate","instruction":"计算收入","sheet_name":"销售明细","selection":"E2:E7","rows":100,"columns":26,"headers":["产品","月份","销量","单价","收入"]}|kw))

class AgentTests(unittest.TestCase):
    def test_fill(self):
        self.assertEqual(expand_formula("=C2*D2",req()),[[f"=C{r}*D{r}"] for r in range(2,8)])
    def test_absolute_and_horizontal(self):
        self.assertEqual(expand_formula("=A2*$B$1",req(selection="E2:F3")), [["=A2*$B$1","=B2*$B$1"],["=A3*$B$1","=B3*$B$1"]])
    def test_reject_dangerous_or_invalid(self):
        for f in ["=WEBSERVICE(\"https://example.com\")","=HYPERLINK(\"https://example.com\",\"x\")","=Sheet2!A1","=[Book.xlsx]A1","=cmd|' /C calc'!A1","=INDIRECT(\"A1\")","=E4+1","=SUM(A:A)","=ZZ99990","=SUM(A1:A99","=SUM(A1:A1000)","=UNKNOWN(A1)","not formula","=C2*","=SUM()","=C2 D2"]:
            with self.subTest(f=f), self.assertRaises(Exception):
                expand_formula(f,req())
    def test_reject_shifted_outside_sheet(self):
        with self.assertRaises(ValueError): expand_formula("=A99",req())
    def test_reject_fill_limit(self):
        with self.assertRaises(ValueError): expand_formula("=A1",req(selection="B1:Z100"))
    @patch("backend.agent.call_model",side_effect=AssertionError("must not invoke Ollama"))
    def test_reported_sum(self,mock):
        for instruction in ["计算 E2:E7 的总收入","要计算 E2:E7 的和 E9 是目标单元格","求和 E2:E7","计算 E2:E7 的总收入，写入 E9"]:
            with self.subTest(instruction=instruction):
                r=TestClient(app).post("/api/agent/plan",json=req(instruction=instruction,selection="E9",headers=[]).model_dump())
                self.assertEqual(r.status_code,200,r.text)
                self.assertEqual(r.json()["source"],"rules")
                self.assertEqual(r.json()["formulas"],[["=SUM(E2:E7)"]])
        mock.assert_not_called()
    @patch("backend.agent.call_model",side_effect=AssertionError("must not invoke Ollama"))
    def test_demo_examples(self,mock):
        for instruction,selection,expected in [
            ("用销量乘以单价计算收入","E2:E7",[[f"=C{r}*D{r}"] for r in range(2,8)]),
            ("将 E 列收入乘以 1.05","F2:F7",[[f"=E{r}*1.05"] for r in range(2,8)]),
            ("计算 E2:E7 的平均值","E9",[["=AVERAGE(E2:E7)"]]),
            ("计算 C2*D2","E2",[["=C2*D2"]]),
            ("=SUM(E2:E7)","E9",[["=SUM(E2:E7)"]]),
        ]:
            with self.subTest(instruction=instruction):
                self.assertEqual(plan(req(instruction=instruction,selection=selection))["formulas"],expected)
        mock.assert_not_called()
    @patch("backend.agent.call_model",side_effect=AssertionError("must not invoke Ollama"))
    def test_rule_safety(self,mock):
        for instruction,selection in [("计算 E2:E7 的总收入","E5"),("计算 E2:E7 的总收入，写入 F9","E9"),("计算 A1:A101 的总和","E9"),("=WEBSERVICE(\"https://example.com\")","E9")]:
            with self.subTest(instruction=instruction):
                r=TestClient(app).post("/api/agent/plan",json=req(instruction=instruction,selection=selection).model_dump())
                self.assertEqual(r.status_code,400,r.text)
        mock.assert_not_called()
    def test_ambiguous_and_complex_defer(self):
        self.assertIsNone(deterministic_proposal(req(instruction="用销量乘以单价计算收入",headers=["销量","销量","单价","收入"])))
        self.assertIsNone(deterministic_proposal(req(instruction="计算 E2:E7 的总收入，只包括产品 A",selection="E9")))
        self.assertIsNone(deterministic_proposal(req(instruction="计算 E2:E7 的总收入",selection="F2:F7")))
        self.assertIsNone(deterministic_proposal(req(instruction="解释公式",mode="explain",selection="E9")))
    @patch("backend.agent.call_model",return_value=Proposal(action="formula",formula="=C2*D2",message="销量 × 单价"))
    def test_api_preview(self,mock):
        r=TestClient(app).post("/api/agent/plan",json=req().model_dump())
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()["formulas"][-1],["=C7*D7"])
        self.assertEqual(r.json()["status"],"preview")
    @patch("backend.agent.call_model",return_value=Proposal(action="explain",message="两个数相乘"))
    def test_explain_readonly(self,mock):
        r=TestClient(app).post("/api/agent/plan",json=req(mode="explain",selection="E2",existing_formula="=C2*D2").model_dump())
        self.assertEqual(r.json()["status"],"explain")
        self.assertEqual(r.json()["formulas"],[])
    @patch("backend.agent.call_model",side_effect=ConnectionError("Ollama offline"))
    def test_offline(self,mock):
        r=TestClient(app).post("/api/agent/plan",json=req().model_dump())
        self.assertEqual(r.status_code,503)
    @patch("backend.agent.call_model",return_value=Proposal(action="formula",formula="=C2*D2",message="test"))
    def test_explain_mismatched_action(self,mock):
        r=TestClient(app).post("/api/agent/plan",json=req(mode="explain",selection="E2",existing_formula="=C2*D2").model_dump())
        self.assertEqual(r.status_code,400)
    @patch("backend.agent.httpx.Client")
    def test_protocol(self,ctor):
        client=ctor.return_value.__enter__.return_value
        client.get.return_value.json.return_value={"models":[{"name":"qwen3:4b"}]}
        client.post.return_value.json.return_value={"message":{"content":'{"action":"formula","formula":"=C2*D2","message":"收入"}'}}
        p=call_model(req())
        self.assertEqual(p.formula,"=C2*D2")
        args=client.post.call_args
        self.assertEqual(args.args[0],"http://127.0.0.1:11434/api/chat")
        self.assertFalse(args.kwargs["json"]["stream"])
        self.assertEqual(args.kwargs["json"]["model"],"qwen3:4b")

if __name__=="__main__": unittest.main()
