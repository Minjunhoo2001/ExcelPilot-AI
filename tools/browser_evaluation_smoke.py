import os
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from playwright.sync_api import sync_playwright
from openpyxl import load_workbook
from backend.tests.test_regression import V
from backend.evaluation import EvaluationRequest,run_evaluation

with TemporaryDirectory() as tmp,sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
    page=browser.new_page(viewport={'width':1440,'height':900},accept_downloads=True)
    page.set_default_timeout(30000);page.on('dialog',lambda d:d.accept())
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto((os.getenv("EXCELPILOT_TEST_URL","http://127.0.0.1:8765")),wait_until='networkidle')
    page.get_by_text('示例工作簿已就绪',exact=True).wait_for()
    page.locator(".professional-tools summary").click()
    page.get_by_role('button',name='模型评价 / 生存分析',exact=True).click()
    page.get_by_role('button',name='打开模型评价模拟队列').click()
    page.get_by_text('回归模拟数据已就绪',exact=True).wait_for()
    def run(name,img):
        page.get_by_role('button',name='执行评价 · 生成 Sheet').click()
        page.get_by_text('已生成「'+name+'」',exact=True).wait_for()
        page.get_by_role('img',name=img,exact=True).wait_for()
    def export(name):
        with page.expect_download() as d:page.get_by_role('button',name='导出 XLSX').click()
        f=Path(tmp)/name;d.value.save_as(f);return load_workbook(f)
    def svg(name,button):
        with page.expect_download() as d:page.get_by_role('button',name=button).click()
        f=Path(tmp)/name;d.value.save_as(f);root=ET.parse(f).getroot();assert root.tag=='{http://www.w3.org/2000/svg}svg';assert len(list(root.iter()))>10
    def ref(method,**kw):
        common=dict(selection='A1:H241',rows=300,columns=26,values=V,method=method)
        return run_evaluation(EvaluationRequest(**(common|kw)))
    run('ROC 评价','ROC 曲线')
    r=ref('roc',outcome='B',event='case',score='E')
    w=export('roc.xlsx');rows=list(w['ROC 评价'].values)
    assert abs(rows[5][1]-r['table'][5][1])<1e-10;assert w['模拟随访队列'].max_row==241
    w.close();svg('roc.svg','下载 ROC 矢量图 SVG')
    if os.getenv('VISUAL_QA'):page.get_by_role('img',name='ROC 曲线',exact=True).screenshot(path='/tmp/excel080-roc.png')
    page.get_by_role('button',name='返回原表').click()
    page.get_by_label('阈值模式').select_option('manual');page.get_by_label('手动阈值').fill('0')
    page.get_by_role('button',name='执行评价 · 生成 Sheet').click()
    page.get_by_text('已生成「ROC 评价 2」',exact=True).wait_for()
    w=export('manual.xlsx');rows={r[0]:r[1] for r in w['ROC 评价 2'].values if r[0]}
    ref2=ref('roc',outcome='B',event='case',score='E',threshold_mode='manual',threshold=0)
    m={r[0]:r[1] for r in ref2['table'] if r[0]};assert rows['TP']==m['TP'] and rows['FP']==m['FP'];w.close()
    page.get_by_role('button',name='返回原表').click()
    page.get_by_label('评价方法').select_option('km')
    page.get_by_label('事件状态列').select_option('H')
    page.get_by_label('事件值（编码为 1）').select_option('1')
    page.get_by_label('随访时间列').select_option('G')
    page.get_by_label('分组列').select_option('B')
    run('KM 生存分析','Kaplan–Meier 生存曲线')
    w=export('km.xlsx');rows=list(w['KM 生存分析'].values)
    r=ref('km',outcome='H',event=1,time='G',group='B')
    assert abs(rows[6][1]-r['table'][6][1])<1e-10;assert rows[1][4]==r['table'][1][4];w.close()
    svg('km.svg','下载 KM 矢量图 SVG')
    if os.getenv('VISUAL_QA'):page.get_by_role('img',name='Kaplan–Meier 生存曲线',exact=True).screenshot(path='/tmp/excel080-km.png')
    page.get_by_role('button',name='返回原表').click()
    page.get_by_role('button',name='多步骤 Agent').click()
    page.get_by_role('textbox',name='工作流选区').fill('A1:H241')
    page.get_by_role('textbox',name='工作流指令').fill('ROC 结局 disease 阳性 case 评分 OMWI 方向 高 阈值 Youden，KM 生存分析 状态 event 事件 1 时间 followup 分组 disease')
    page.get_by_role('button',name='规划并预览').click()
    page.get_by_text('工作流预览（未写入）').wait_for()
    page.get_by_role('img',name='ROC 曲线',exact=True).wait_for()
    page.get_by_role('img',name='Kaplan–Meier 生存曲线',exact=True).wait_for()
    page.get_by_role('button',name='确认生成 Sheet').click()
    page.get_by_text('已生成 4 个 Agent 结果 Sheet，原表保留。').wait_for()
    w=export('agent.xlsx');assert abs(list(w['Agent KM 生存分析'].values)[6][1]-r['table'][6][1])<1e-10
    w.close();assert not errors,errors
    print('EVALUATION BROWSER PASS')
    browser.close()
