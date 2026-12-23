"""Test preview, cancel, stale source, actual workbook export, and no-model workflow."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
from openpyxl import load_workbook

with TemporaryDirectory() as tmp,sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'))
    page=browser.new_page(viewport={'width':1440,'height':900},accept_downloads=True)
    page.on('dialog',lambda d:d.accept())
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto((os.getenv("EXCELPILOT_TEST_URL","http://127.0.0.1:8765")),wait_until='networkidle')
    page.get_by_text('示例工作簿已就绪',exact=True).wait_for()
    page.locator(".professional-tools summary").click()
    page.get_by_role('button',name='多步骤 Agent').click()
    page.get_by_role('button',name='打开科研工作流示例').click()
    page.get_by_text('科研工作流示例已就绪',exact=True).wait_for()
    def preview():
        page.get_by_role('button',name='规划并预览').click()
        page.get_by_text('工作流预览（未写入）',exact=True).wait_for()
        assert '本地规则 · 无需模型' in page.locator('.workflow-result').inner_text()
    def export(name):
        with page.expect_download() as d:page.get_by_role('button',name='导出 XLSX').click()
        f=Path(tmp)/name;d.value.save_as(f);return load_workbook(f)
    preview()
    w=export('preview.xlsx');assert w.sheetnames==['模拟样本'];assert w['模拟样本'].max_row==11;w.close()
    page.get_by_role('button',name='取消',exact=True).click()
    w=export('cancel.xlsx');assert w.sheetnames==['模拟样本'];w.close()
    preview()
    page.get_by_role('button',name='确认生成 Sheet').click()
    page.get_by_text('已生成 3 个 Agent 结果 Sheet，原表保留。',exact=True).wait_for()
    w=export('result.xlsx')
    assert w.sheetnames==['模拟样本','Agent 处理结果','Agent 分组计数','Agent 执行记录'],w.sheetnames
    assert w['模拟样本'].max_row==11
    assert [r[0] for r in list(w['Agent 处理结果'].values)[1:]]==['S002','S003','S004','S006','S007','S009']
    assert list(w['Agent 分组计数'].values)==[('疾病状态','样本数'),('病例',4),('健康',2)]
    assert [r[4] for r in list(w['Agent 执行记录'].values)[1:]]==[9,6,6]
    w.close()
    page.get_by_role('button',name='返回原表').click()
    # Invalid instructions produce error without output.
    page.get_by_role('textbox',name='工作流指令').fill('筛选 年龄 > 100，按 疾病状态 分组统计')
    page.get_by_role('button',name='规划并预览').click()
    page.get_by_role('alert').filter(has_text='第 2 步').wait_for()
    w=export('error.xlsx');assert len(w.sheetnames)==4;w.close()
    # Preview becomes stale after the source is modified in the grid.
    page.get_by_role('textbox',name='工作流指令').fill('筛选 年龄 > 40')
    preview()
    box=page.locator('canvas').last.bounding_box()
    page.mouse.click(box['x']+205,box['y']+55)
    page.keyboard.type('99');page.keyboard.press('Enter')
    page.wait_for_timeout(350)
    page.get_by_role('button',name='确认生成 Sheet').click()
    page.get_by_role('alert').filter(has_text='源数据已变化').wait_for()
    w=export('stale.xlsx');assert len(w.sheetnames)==4 and w['模拟样本']['B2'].value==99;w.close()
    assert not errors,errors
    browser.close();print('WORKFLOW BROWSER PASS')
