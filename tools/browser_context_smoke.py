import os
from tempfile import TemporaryDirectory
from pathlib import Path
from openpyxl import load_workbook
from playwright.sync_api import sync_playwright
with TemporaryDirectory() as tmp,sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
    page=browser.new_page(viewport={'width':1440,'height':900},accept_downloads=True)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.on('dialog',lambda d:d.accept())
    page.goto((os.getenv("EXCELPILOT_TEST_URL","http://127.0.0.1:8765")),wait_until='networkidle')
    page.get_by_text('示例工作簿已就绪',exact=True).wait_for()
    page.locator(".professional-tools summary").click()
    page.get_by_role("button",name="生成 / 填充",exact=True).click()
    page.get_by_role('button',name='计算 E2:E7 的总收入').click()
    page.get_by_title('发送',exact=True).click()
    page.get_by_text('写入预览',exact=True).wait_for()
    assert '=SUM(E2:E7)' in page.locator('.formula-list').inner_text()
    page.get_by_role('button',name='确认写入',exact=True).click()
    page.locator('.compose textarea').fill('改成平均值')
    page.get_by_title('发送',exact=True).click()
    page.get_by_text('写入预览',exact=True).wait_for()
    assert '=AVERAGE(E2:E7)' in page.locator('.formula-list').inner_text()
    assert '无需模型' in page.locator('.reply').inner_text()
    page.get_by_role('button',name='确认写入',exact=True).click()
    with page.expect_download() as d:page.get_by_role('button',name='导出 XLSX').click()
    target=Path(tmp)/'avg.xlsx';d.value.save_as(target)
    w=load_workbook(target);assert w['销售明细']['E9'].value=='=AVERAGE(E2:E7)';w.close()
    page.get_by_role('button',name='清除上下文').click()
    assert page.get_by_role('button',name='清除上下文').is_disabled()
    assert not errors,errors
    browser.close();print('FORMULA CONTEXT BROWSER PASS')
