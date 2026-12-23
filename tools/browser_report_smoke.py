import os,json
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
from openpyxl import load_workbook
from backend.tests.test_report import PROMPT,req
from backend.workflow import run_workflow

with TemporaryDirectory() as tmp,sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
    page=browser.new_page(viewport={'width':1440,'height':900},accept_downloads=True)
    page.set_default_timeout(30000)
    page.on('dialog',lambda d:d.accept())
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto((os.getenv("EXCELPILOT_TEST_URL","http://127.0.0.1:8765")),wait_until='networkidle')
    page.get_by_text('示例工作簿已就绪',exact=True).wait_for()
    page.locator(".professional-tools summary").click()
    page.get_by_role('button',name='科研报告',exact=True).click()
    page.get_by_role('button',name='打开科研报告模拟队列').click()
    page.get_by_text('回归模拟数据已就绪',exact=True).wait_for()
    assert page.get_by_label('工作流指令').input_value()==PROMPT
    page.get_by_role('button',name='规划并预览').click()
    page.get_by_text('工作流预览（未写入）').wait_for()
    assert not page.get_by_role('button',name='预览科研报告').count()
    page.get_by_role('button',name='确认生成 Sheet 与报告').click()
    page.get_by_text('已生成 6 个 Agent 结果 Sheet，原表保留。').wait_for()
    page.get_by_label('报告标题').fill('OMWI 模拟科研报告 <测试>')
    page.get_by_label('研究问题').fill('<script>alert(1)</script>')
    page.get_by_role('button',name='预览科研报告').click()
    frame=page.frame_locator('iframe[title="科研报告正文"]')
    frame.locator('h1').wait_for()
    assert frame.locator('h1').inner_text()=='OMWI 模拟科研报告 <测试>'
    assert frame.locator('svg').count()==3
    assert frame.get_by_text('<script>alert(1)</script>',exact=True).count()==1
    assert frame.locator('script').count()==0
    if os.getenv('VISUAL_QA'):page.screenshot(path='/tmp/excel090-report.png')
    page.get_by_role('button',name='关闭预览').click()
    def download(button,name):
        with page.expect_download() as d:page.get_by_role('button',name=button,exact=True).click()
        f=Path(tmp)/name;d.value.save_as(f);return f
    html=download('下载 HTML','report.html').read_text(encoding='utf-8')
    assert '<script>' not in html and '&lt;script&gt;' in html and html.count('<svg')==3
    assert '0.64357' in html and 'Log-rank' in html
    md=download('下载 Markdown','report.md').read_text(encoding='utf-8')
    assert '0.64357' in md and 'Methods' in md
    evidence=json.loads(download('证据 JSON','evidence.json').read_text(encoding='utf-8'))
    ref=run_workflow(req())
    assert evidence['analyses']==ref['analyses']
    assert evidence['report']==ref['report']
    assert evidence['summary_source']=='rules' and 'data' not in evidence
    page.route('**/api/report/organize',lambda route:route.fulfill(json={'selected_ids':['F01','F04'],'source':'llm','model':'mock'}))
    page.get_by_role('button',name='AI 组织摘要').click()
    page.get_by_text('摘要 · AI 组织',exact=True).wait_for()
    e=json.loads(download('证据 JSON','ai.json').read_text(encoding='utf-8'))
    assert e['summary_ids']==['F01','F04'] and e['summary_source']=='llm'
    page.unroute('**/api/report/organize')
    page.route('**/api/report/organize',lambda route:route.fulfill(json={'selected_ids':['F99']}))
    page.get_by_role('button',name='AI 组织摘要').click()
    page.get_by_role('alert').filter(has_text='摘要证据编号无效').wait_for()
    page.get_by_role('button',name='规则摘要').click()
    page.get_by_text('摘要 · 规则生成',exact=True).wait_for()
    f=download('导出 XLSX','report.xlsx')
    w=load_workbook(f)
    assert w['模拟随访队列'].max_row==241
    assert abs(list(w['Agent ROC 评价'].values)[5][1]-ref['analyses'][2]['chart']['auc'])<1e-10
    w.close()
    assert not errors,errors
    print('REPORT BROWSER PASS')
    browser.close()
