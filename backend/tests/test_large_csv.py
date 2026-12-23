import unittest,csv
from io import BytesIO,StringIO
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from backend.bridge import from_delimited,to_xlsx
from backend.main import app
from backend.workflow import WorkflowRequest,run_workflow
from backend.clean import CleanRequest,clean_plan
from backend.analysis import AnalysisRequest,analyze
from openpyxl.utils import get_column_letter

class TestLargeCSV(unittest.TestCase):
    def test_csv_roundtrip(self):
        raw='sample_id,age,disease,score,note,long_id\r\n001,45,病例,1e-5,"a,b",1234567890123456789\r\n002,,健康,0.42,"=SUM(A1:A2)",0003\r\n'.encode('utf-8-sig')
        s,w=from_delimited(raw,'metadata.csv')
        book=load_workbook(BytesIO(to_xlsx(s)));sh=book.active
        self.assertEqual(sh['A2'].value,'001');self.assertEqual(sh['B2'].value,45)
        self.assertEqual(sh['D2'].value,1e-5);self.assertEqual(sh['E2'].value,'a,b')
        self.assertEqual(sh['E3'].data_type,'s');self.assertEqual(sh['E3'].value,'=SUM(A1:A2)')
        self.assertEqual(sh['F2'].value,'1234567890123456789');self.assertIsNone(sh['B3'].value)
    def test_other_encodings(self):
        for raw,name in [('编号,状态\n001,健康\n'.encode('gb18030'),'a.csv'),('ID\t年龄\n001\t45\n'.encode('utf-16'),'a.tsv')]:
            s,_=from_delimited(raw,name);w=load_workbook(BytesIO(to_xlsx(s)));self.assertEqual(w.active['A2'].value,'001')
    def test_multiline_and_semicolon(self):
        s,_=from_delimited(b'id;note\n001;"line 1\nline 2"\n','a.csv')
        self.assertEqual(load_workbook(BytesIO(to_xlsx(s))).active['B2'].value,'line 1\nline 2')
    def test_bad_csv(self):
        for raw in [b'',b'abc\x00def',b'id,note\n001,"not closed']:
            with self.assertRaises(ValueError):from_delimited(raw,'a.csv')
    def test_api(self):
        res=TestClient(app).post('/api/workbooks/import',files={'file':('test.csv',b'age,disease\n45,case\n')})
        self.assertEqual(res.status_code,200);self.assertIn('UTF',res.text.upper())
    def test_large_metadata_workflow_and_analysis(self):
        n=3240;w=24
        rows=[['sample_id','age','disease']+[f'feature_{j}' for j in range(w-3)]]
        rows += [[f'S{i:05d}',None if i%10==0 else 30+i%40,'case' if i%2 else 'control']+[i%11]*(w-3) for i in range(n)]
        rows[-1]=rows[-2][:]
        selection=f'A1:{get_column_letter(w)}{n+1}'
        args=dict(selection=selection,rows=3300,columns=26,values=rows,header=True)
        out=run_workflow(WorkflowRequest(**args,instruction='删除重复样本，筛选age大于 40 岁的记录，按疾病状态分组统计，并绘制柱状图'))
        expected=[r for r in rows[1:-1] if r[1] is not None and r[1]>40]
        self.assertEqual(out['data'][1:],expected);self.assertEqual(sum(r[1] for r in out['analyses'][0]['table'][1:]),len(expected))
        self.assertEqual(out['logs'][0]['after'],3239)
        self.assertIn('disease',out['logs'][-1]['target'])
        r=clean_plan(CleanRequest(**args,instruction='筛选 age > 40'));self.assertGreater(r['matches'],1000)
        a=analyze(AnalysisRequest(**args,action='describe',x='age'));self.assertEqual(a['table'][1][1],2916)
