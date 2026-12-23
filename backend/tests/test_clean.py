import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.clean import CleanRequest,CleanOperation,clean_plan
from backend.main import app
from backend.bridge import to_xlsx,cleaning_demo_snapshot
from openpyxl import load_workbook
from io import BytesIO

VALUES=[["ID","Name","Qty","Date"],["001"," Alice ",8,"2026/12/1"],["001"," Alice ",8,"2026/12/1"],["002","BOB",None,"2026年12月2日"],["003","carol",12,"2026-02-30"],["004","Dave","15","bad"]]
def req(instruction,**kw):
    return CleanRequest(**({"instruction":instruction,"selection":"A1:D6","rows":100,"columns":26,"header":True,"values":VALUES}|kw))

class CleanTests(unittest.TestCase):
    @patch("backend.clean.llm_operation",side_effect=AssertionError("must not call model"))
    def test_rules(self,mock):
        for prompt,action in [("检测缺失值","missing"),("查找重复记录","duplicates"),("删除重复记录","deduplicate"),("去除首尾空格","trim"),("用 0 填充缺失值","fill"),("用均值填充缺失值","mean"),("统一为大写","upper"),("统一日期格式","date"),("按 C 列升序排序","sort"),("筛选 C 列 >= 10","filter")]:
            self.assertEqual(clean_plan(req(prompt))["action"],action)
        mock.assert_not_called()
    def test_missing_report(self):
        r=clean_plan(req("检测缺失值"));self.assertEqual(r["status"],"report");self.assertEqual(r["matches"],1);self.assertEqual(r["hits"][0]["row"],4)
    def test_dedup(self):
        r=clean_plan(req("删除重复记录"));self.assertEqual(r["matches"],1)
        self.assertEqual(r["values"][2],VALUES[3]);self.assertEqual(r["values"][-1],[None]*4);self.assertEqual(r["values"][0],VALUES[0])
    def test_dedup_key(self):
        v=[["ID","name"],["001","A"],["001","B"],["002","C"]]
        r=clean_plan(req("按 A 列去重",selection="A1:B4",values=v))
        self.assertEqual(r["values"],[v[0],v[1],v[3],[None,None]])
    def test_trim(self):
        r=clean_plan(req("去除首尾空格"));self.assertEqual(r["values"][1][1],"Alice");self.assertEqual(r["values"][1][0],"001")
    def test_fill(self):
        r=clean_plan(req("用 0 填充缺失值"));self.assertEqual(r["values"][3][2],0)
    def test_column_fill(self):
        r=clean_plan(req("用 0 填充 C 列缺失值"));self.assertEqual(r["values"][3][2],0)
    def test_mean(self):
        r=clean_plan(req("用均值填充缺失值"));self.assertAlmostEqual(r["values"][3][2],43/4)
    def test_dates(self):
        r=clean_plan(req("统一日期格式"));self.assertEqual(r["values"][1][3],"2026-12-01");self.assertEqual(r["values"][3][3],"2026-12-02");self.assertEqual(r["values"][4][3],"2026-02-30")
    def test_number(self):
        r=clean_plan(req("转换为数字"));self.assertEqual(r["values"][5][2],15);self.assertEqual(r["values"][1][0],"001")
    def test_sort(self):
        r=clean_plan(req("按 C 列升序排序"));self.assertEqual([row[2] for row in r["values"][1:]],[8,8,12,"15",None])
        self.assertEqual(r["values"][-1][0],"002")
    def test_filter(self):
        r=clean_plan(req("筛选 C 列 >= 10"));self.assertEqual(r["status"],"report");self.assertEqual(r["matches"],2);self.assertEqual(r["hits"][0]["row"],5);self.assertEqual(r["values"],[])
    def test_natural_threshold(self):
        for instruction in ["筛选出 Qty 大于10的样本","选出 C 列大于等于12的记录"]:
            self.assertEqual(clean_plan(req(instruction))["matches"],2)
    def test_filter_full_output_not_capped(self):
        v=[["ID","Qty"]]+[[str(i).zfill(4),i] for i in range(300)]
        r=clean_plan(req("筛选 B 列 >= 0",selection="A1:B301",values=v,rows=500))
        self.assertEqual(r["matches"],300);self.assertEqual(len(r["hits"]),200)
        self.assertEqual(r["result_values"],v)
        r=clean_plan(req("筛选 B 列 > 500",selection="A1:B301",values=v,rows=500))
        self.assertEqual(r["result_values"],[v[0]])
    def test_fill_after_dedup_never_creates_fake_record(self):
        dedup=clean_plan(req("删除重复记录"))["values"]
        out=clean_plan(req("用 0 填充缺失值",values=dedup))
        self.assertEqual(out["values"][-1],[None]*4)
        self.assertEqual(out["changed"],1)
        report=clean_plan(req("检测缺失值",values=dedup))
        self.assertEqual(report["matches"],1)
    def test_numeric_text_sort_and_filter(self):
        v=[["ID","Qty"],["001",20],["002","15"],["003",12],["004",0],["005","03"],[None,None]]
        r=clean_plan(req("按 B 列升序排序",selection="A1:B7",values=v))
        self.assertEqual([row[1] for row in r["values"][1:]],[0,12,"15",20,"03",None])
        r=clean_plan(req("按 B 列降序排序",selection="A1:B7",values=v))
        self.assertEqual([row[1] for row in r["values"][1:]],[20,"15",12,0,"03",None])
        r=clean_plan(req("筛选 B 列 >= 10",selection="A1:B7",values=v))
        self.assertEqual(r["matches"],3)
        self.assertEqual(r["message"],"筛选匹配 3 / 5 行")
    def test_single_column_missing_can_fill(self):
        r=clean_plan(req("用 0 填充缺失值",selection="D2:D4",header=False,values=[[12],[None],[4]]))
        self.assertEqual(r["values"],[[12],[0],[4]])
    def test_no_header(self):
        r=clean_plan(req("去除首尾空格",selection="B2:B3",values=[[" a "],[" b "]],header=False));self.assertEqual(r["values"],[["a"],["b"]])
    def test_invalid(self):
        for r in [req("按 Z 列升序排序"),req("去重",selection="A1:D7"),req("去重",operation={"action":"exec"})]:
            with self.assertRaises(ValueError):clean_plan(r)
    @patch("backend.clean.llm_operation",return_value=CleanOperation(action="sort",column="C",direction="desc"))
    def test_llm(self,mock):
        r=clean_plan(req("请把这些记录根据数量从高到低整理"));self.assertEqual(r["source"],"llm");self.assertEqual(r["status"],"preview")
    def test_api(self):
        r=TestClient(app).post("/api/clean/plan",json=req("筛选 C 列 >= 10").model_dump());self.assertEqual(r.status_code,200);self.assertEqual(r.json()["matches"],2)
    def test_demo(self):
        w=load_workbook(BytesIO(to_xlsx(cleaning_demo_snapshot())));s=w.active;self.assertEqual(s["A2"].value,"001");self.assertEqual(s["D3"].value,None)
if __name__=="__main__":unittest.main()
