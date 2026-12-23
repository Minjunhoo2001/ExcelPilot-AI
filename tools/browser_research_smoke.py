import os
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
from openpyxl import load_workbook
from scipy import stats
with TemporaryDirectory() as tmp,sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
    page=browser.new_page(viewport={'width':1440,'height':900},accept_downloads=True)
    page.set_default_timeout(30000);page.on('dialog',lambda d:d.accept())
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto('http://127.0.0.1:8765',wait_until='networkidle')
    page.get_by_text('示例工作簿已就绪',exact=True).wait_for()
    page.locator(".professional-tools summary").click()
    page.get_by_role('button',name='科研统计',exact=True).click()
    page.get_by_role('button',name='打开科研模拟数据').click()
    page.get_by_text('科研统计模拟数据已就绪',exact=True).wait_for()
    page.get_by_role('button',name='执行科研统计 · 生成 Sheet').click()
    page.get_by_text('已生成「Table 1」',exact=True).wait_for()
    def export(name):
        with page.expect_download() as d:page.get_by_role('button',name='导出 XLSX').click()
        f=Path(tmp)/name;d.value.save_as(f);return load_workbook(f)
    w=export('table1.xlsx');rows=list(w['Table 1'].values)
    assert rows[0][2:5]==('总体 (N=12)','healthy (N=6)','case (N=6)'),rows
    assert abs(rows[1][-2]-stats.mannwhitneyu([25,32,35,41,47],[45,52,49,60,55,63],method='asymptotic').pvalue)<1e-10
    assert w['模拟队列'].max_row==13;w.close()
    page.get_by_role('button',name='返回原表').click()
    page.get_by_label('科研方法').select_option('boxplot')
    page.get_by_label('分组列',exact=True).select_option('B')
    page.get_by_label('数值变量',exact=True).select_option('E')
    page.get_by_role('button',name='执行科研统计 · 生成 Sheet').click()
    page.get_by_role('img',name='OMWI · 按 disease 分组').wait_for()
    page.get_by_role('button',name='返回原表').click()
    page.get_by_label('科研方法').select_option('heatmap')
    page.get_by_label('连续变量 C').check();page.get_by_label('连续变量 E').check();page.get_by_label('连续变量 F').check()
    page.get_by_role('button',name='执行科研统计 · 生成 Sheet').click()
    page.get_by_role('img',name='Spearman 相关性热图').wait_for()
    page.get_by_role('button',name='返回原表').click()
    page.get_by_role('button',name='多步骤 Agent').click()
    page.get_by_role('textbox',name='工作流选区').fill('A1:F13')
    page.get_by_role('textbox',name='工作流指令').fill('按 disease 生成 Table 1 连续 age|OMWI 分类 gender')
    page.get_by_role('button',name='规划并预览').click()
    page.get_by_text('工作流预览（未写入）').wait_for()
    page.get_by_role('button',name='确认生成 Sheet').click()
    page.get_by_text('已生成 3 个 Agent 结果 Sheet，原表保留。').wait_for()
    w=export('workflow-research.xlsx')
    assert list(w['Agent 基线特征 Table 1'].values)==rows
    w.close();assert not errors,errors
    browser.close();print('RESEARCH BROWSER PASS')
