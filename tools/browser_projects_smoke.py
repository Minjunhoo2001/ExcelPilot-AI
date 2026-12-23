"""Start server with isolated EXCELPILOT_DATA_DIR before running."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
from openpyxl import load_workbook

with TemporaryDirectory() as tmp,sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
    page=browser.new_page(viewport={'width':1440,'height':900},accept_downloads=True)
    page.set_default_timeout(30000)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.on('dialog',lambda d:d.accept())
    def edit(value):
        box=page.locator('canvas').last.bounding_box()
        page.mouse.click(box['x']+320,box['y']+55)
        page.keyboard.type(str(value));page.keyboard.press('Enter')
    def export():
        with page.expect_download() as d:page.get_by_role('button',name='导出 XLSX').click()
        f=Path(tmp)/'export.xlsx';d.value.save_as(f)
        w=load_workbook(f);value=w['销售明细']['C2'].value;w.close();return value
    def projects():
        return page.request.get((os.getenv("EXCELPILOT_TEST_URL","http://127.0.0.1:8765")+'/api/projects')).json()['projects']
    page.goto((os.getenv("EXCELPILOT_TEST_URL","http://127.0.0.1:8765")),wait_until='networkidle')
    page.get_by_text('示例工作簿已就绪',exact=True).wait_for()
    page.wait_for_timeout(1000)
    page.get_by_label('工作簿文件名').fill('保存实验')
    edit(130)
    page.locator('.save-ok').filter(has_text='本地已保存').wait_for()
    records=projects();assert len(records)==1,records;pid=records[0]['id']
    saved=page.request.get((os.getenv("EXCELPILOT_TEST_URL","http://127.0.0.1:8765")+'/api/projects/')+pid).json()
    sid=saved['snapshot']['sheetOrder'][0]
    assert saved['snapshot']['sheets'][sid]['cellData']['1']['2']['v']==130
    page.get_by_text('说明',exact=True).click()
    page.get_by_role('button',name='本地保存',exact=True).click()
    page.get_by_text('工作簿已保存至本地项目。',exact=True).wait_for()
    page.reload(wait_until='networkidle')
    page.get_by_text('已恢复最近项目：保存实验',exact=True).wait_for()
    page.get_by_text('销售明细',exact=True).click()
    assert export()==130
    edit(155);page.get_by_role('button',name='本地保存',exact=True).click()
    page.get_by_text('工作簿已保存至本地项目。',exact=True).wait_for()
    assert export()==155
    page.get_by_role('button',name='本地项目',exact=True).click()
    page.get_by_role('dialog',name='本地项目管理').wait_for()
    if os.getenv('VISUAL_QA'):page.screenshot(path='/tmp/excel100-project.png')
    page.get_by_role('button',name='历史',exact=True).click()
    page.get_by_role('button',name='恢复为副本').last.click()
    page.get_by_text('已恢复为独立项目，原项目不变。',exact=True).wait_for()
    assert export()==130
    assert len(projects())==2
    page.get_by_role('button',name='本地项目',exact=True).click()
    row=page.locator('.project-row').filter(has=page.get_by_text('保存实验',exact=True))
    row.get_by_role('button',name='打开',exact=True).click()
    page.get_by_text('已打开项目：保存实验',exact=True).wait_for()
    assert export()==155
    # Two real pages opening the same saved revision; stale page cannot overwrite.
    other=browser.new_page(viewport={'width':1440,'height':900})
    other.on('dialog',lambda d:d.accept());other.on('pageerror',lambda e:errors.append(str(e)))
    # Most recently updated project is the recovered copy; explicitly open original project.
    other.goto((os.getenv("EXCELPILOT_TEST_URL","http://127.0.0.1:8765")),wait_until='networkidle')
    other.get_by_text('已恢复最近项目：',exact=False).wait_for()
    other.get_by_role('button',name='本地项目',exact=True).click()
    row=other.locator('.project-row').filter(has=other.get_by_text('保存实验',exact=True))
    if row.get_by_role('button',name='打开',exact=True).count():row.get_by_role('button',name='打开',exact=True).click();other.get_by_text('已打开项目：保存实验',exact=True).wait_for()
    else:other.get_by_role('button',name='关闭项目管理').click()
    page.get_by_label('工作簿文件名').fill('窗口 A')
    page.get_by_role('button',name='本地保存',exact=True).click()
    page.get_by_text('工作簿已保存至本地项目。',exact=True).wait_for()
    other.get_by_label('工作簿文件名').fill('窗口 B')
    other.get_by_role('button',name='本地保存',exact=True).click()
    other.get_by_text('项目已被其他窗口更新或删除。请另存为新项目，避免覆盖。',exact=True).wait_for()
    other.get_by_role('button',name='另存为新项目').click()
    other.get_by_text('已另存为独立本地项目。',exact=True).wait_for()
    assert {x['name'] for x in projects()}=={'窗口 A','窗口 B','保存实验 · 恢复 v1'}
    assert not errors,errors
    print('PROJECT BROWSER PASS')
    browser.close()
