"""Unified assistant end-to-end. Run with isolated EXCELPILOT_DATA_DIR."""
import os
from tempfile import TemporaryDirectory
from pathlib import Path
from openpyxl import load_workbook
from playwright.sync_api import sync_playwright
from backend.tests.test_report import PROMPT
from backend.tests.test_regression import V

with TemporaryDirectory() as tmp,sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
    page=browser.new_page(viewport={'width':1440,'height':900},accept_downloads=True)
    page.set_default_timeout(30000)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.on('dialog',lambda d:d.accept())
    page.goto(os.getenv('EXCELPILOT_TEST_URL','http://127.0.0.1:8765'),wait_until='networkidle')
    page.get_by_text('示例工作簿已就绪',exact=True).wait_for()
    assert page.get_by_role('button',name='统一 AI 对话',exact=True).count()==1
    def send(task):
        page.get_by_label('统一AI指令').fill(task)
        page.get_by_role('button',name='发送统一指令').click()
    def workbook():
        with page.expect_download() as d:page.get_by_role('button',name='导出 XLSX').click()
        f=Path(tmp)/'test.xlsx';d.value.save_as(f);return load_workbook(f)
    if os.getenv('VISUAL_QA'):page.wait_for_timeout(1000);page.screenshot(path='/tmp/excel100rc2-home.png')
    send('计算 E2:E7 的总收入，写入 E9')
    page.get_by_text('公式预览（未写入）',exact=True).wait_for()
    assert '=SUM(E2:E7)' in page.locator('.formula-list').inner_text()
    page.get_by_role('button',name='确认写入',exact=True).click()
    page.get_by_text('已写入 1 个公式，可撤销。',exact=True).wait_for()
    send('改成平均值')
    page.get_by_text('公式预览（未写入）',exact=True).wait_for()
    assert '=AVERAGE(E2:E7)' in page.locator('.formula-list').inner_text()
    page.get_by_role('button',name='确认写入',exact=True).click()
    page.get_by_text('已写入 1 个公式，可撤销。',exact=True).last.wait_for()
    w=workbook();assert w['销售明细']['E9'].value=='=AVERAGE(E2:E7)';w.close()
    # Stale target must not write after changing Sheet.
    send('计算 E2:E7 的总收入，写入 F9')
    page.get_by_text('公式预览（未写入）',exact=True).wait_for()
    page.get_by_text('说明',exact=True).click()
    page.get_by_role('button',name='确认写入',exact=True).click()
    page.get_by_text('工作簿或工作表已切换，请在当前表重新提交任务',exact=True).wait_for()
    w=workbook();assert w['销售明细']['F9'].value is None;w.close()
    page.get_by_text('销售明细',exact=True).click()
    # Select the record rectangle explicitly, excluding the summary row.
    page.locator('.assistant-context summary').click()
    page.get_by_label('统一数据区域').fill('A1:E7')
    send('在 A1:D7 中选出销量大于 100 的记录')
    page.get_by_text('指令中的数据区域与手动选区冲突',exact=True).wait_for()
    send('在 A1:E7 中选出销量大于 100 的记录')
    page.get_by_text('工作流预览（未写入）',exact=True).wait_for()
    assert '6 → 4' in page.locator('.assistant-thread').inner_text()
    assert '公式的计算值' in page.locator('.assistant-thread').inner_text()
    w=workbook();assert len(w.sheetnames)==2;w.close()
    if os.getenv('VISUAL_QA'):page.get_by_role('button',name='确认生成 Sheet',exact=True).scroll_into_view_if_needed();page.wait_for_timeout(300);page.screenshot(path='/tmp/excel100rc2-filter.png')
    page.get_by_role('button',name='确认生成 Sheet',exact=True).click()
    page.get_by_text('已生成 2 个 Agent 结果 Sheet，原表保留。',exact=True).wait_for()
    w=workbook()
    data=list(w['Agent 处理结果'].values);assert len(data)==5
    assert [r[2] for r in data[1:]]==[120,160,140,180]
    assert [r[4] for r in data[1:]]==[3000,3200,3500,3600]
    assert w['销售明细']['E2'].value=='=C2*D2';w.close()
    # Reuse confirmed workflow report without creating extra sheets.
    send('生成科研报告')
    page.get_by_role('button',name='预览科研报告').wait_for()
    w=workbook();assert len(w.sheetnames)==4;w.close()
    page.get_by_role('button',name='新对话',exact=True).click()
    page.get_by_role('button',name='打开科研模拟队列').click()
    page.get_by_text('回归模拟数据已就绪',exact=True).wait_for()
    send(PROMPT+'，并生成科研报告')
    page.get_by_text('工作流预览（未写入）',exact=True).wait_for()
    page.get_by_role('button',name='确认生成 Sheet',exact=True).click()
    page.get_by_text('已生成 6 个 Agent 结果 Sheet，原表保留。',exact=True).wait_for()
    page.get_by_role('button',name='预览科研报告').click()
    frame=page.frame_locator('iframe[title="科研报告正文"]')
    frame.locator('h1').wait_for()
    assert frame.locator('svg').count()==3
    page.get_by_role('button',name='关闭预览').click()
    w=workbook();assert w['模拟随访队列'].max_row==241
    assert abs(list(w['Agent ROC 评价'].values)[5][1]-0.6435714285714286)<1e-10;w.close()
    assert not errors,errors
    print('UNIFIED ASSISTANT BROWSER PASS')
    browser.close()
