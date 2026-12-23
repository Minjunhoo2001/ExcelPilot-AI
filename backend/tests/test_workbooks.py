import unittest
from io import BytesIO
from datetime import datetime
from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from backend.main import app
from backend.bridge import to_xlsx, from_xlsx, MAX_ROWS

class WorkbookTests(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(app)

    def fixture(self):
        wb=Workbook(); ws=wb.active;ws.title="明细"
        ws["A1"]="编号";ws["B1"]="数量";ws["C1"]="金额"
        ws["A1"].font=Font(bold=True,color="FF0000");ws["A1"].fill=PatternFill("solid",fgColor="334455")
        ws["A2"]="00123";ws["B2"]=3;ws["C2"]="=B2*10"
        ws["A3"]=True;ws["B3"]=datetime(2026,12,18);ws["C3"]="=SUM(B2:B2)"
        ws["A4"]="=literal";ws["A4"].data_type="s"
        ws.merge_cells("A5:B5");ws["A5"]="合并"
        ws.column_dimensions["A"].width=25;ws.row_dimensions[1].height=30
        other=wb.create_sheet("说明");other["A1"]="中文"
        out=BytesIO();wb.save(out);return out.getvalue()

    def test_health(self):
        self.assertEqual(self.client.get("/api/health").json()["status"],"ok")

    def test_round_trip(self):
        result=self.client.post("/api/workbooks/import",files={"file":("测试.xlsx",self.fixture())})
        self.assertEqual(result.status_code,200,result.text)
        snap=result.json()["snapshot"]
        sh=snap["sheets"][snap["sheetOrder"][0]]
        sh["cellData"]["1"]["1"]={"v":7,"t":2}
        # Explicitly delete a cell.
        del sh["cellData"]["2"]["2"]
        result=self.client.post("/api/workbooks/export",json={"snapshot":snap,"filename":"中文"})
        self.assertEqual(result.status_code,200,result.text[:200])
        wb=load_workbook(BytesIO(result.content)); ws=wb["明细"]
        self.assertEqual(wb.sheetnames,["明细","说明"])
        self.assertEqual(ws["A2"].value,"00123")
        self.assertEqual(ws["B2"].value,7)
        self.assertEqual(ws["C2"].value,"=B2*10")
        self.assertEqual(ws["A3"].value,True)
        self.assertEqual(ws["B3"].value,datetime(2026,12,18))
        self.assertIsNone(ws["C3"].value)
        self.assertEqual(ws["A4"].data_type,"s")
        self.assertEqual(ws["A4"].value,"=literal")
        self.assertIn("A5:B5",str(ws.merged_cells))
        self.assertTrue(ws["A1"].font.bold)
        self.assertEqual(ws["A1"].fill.fgColor.rgb,"FF334455")
        self.assertAlmostEqual(ws.column_dimensions["A"].width,25)
        self.assertAlmostEqual(ws.row_dimensions[1].height,30)
        self.assertEqual(wb["说明"]["A1"].value,"中文")

    def test_new_and_demo(self):
        for route,count in [("new",1),("demo",2)]:
            d=self.client.get("/api/workbooks/"+route).json()["snapshot"]
            wb=load_workbook(BytesIO(to_xlsx(d)))
            self.assertEqual(len(wb.worksheets),count)
        self.assertEqual(wb.worksheets[0]["E2"].value,"=C2*D2")

    def test_bad_input(self):
        for name in ["bad.xls","bad.xlsx"]:
            r=self.client.post("/api/workbooks/import",files={"file":(name,b"oops")})
            self.assertEqual(r.status_code,400)

    def test_export_validation(self):
        s=self.client.get("/api/workbooks/new").json()["snapshot"]
        s["sheets"][s["sheetOrder"][0]]["cellData"][str(MAX_ROWS)]={"0":{"v":"bad"}}
        self.assertEqual(self.client.post("/api/workbooks/export",json={"snapshot":s}).status_code,400)

if __name__=="__main__":
    unittest.main()
