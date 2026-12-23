import os
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
from openpyxl import load_workbook
from backend.tests.test_regression import req
from backend.regression import run_regression

with TemporaryDirectory() as tmp,sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
    page=browser.new_page(viewport={'width':1440,'height':900},accept_downloads=True)
    page.set_default_timeout(30000);page.on('dialog',lambda d:d.accept())
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto('http://127.0.0.1:8765',wait_until='networkidle')
    page.get_by_text('示例工作簿已就绪',exact=True).wait_for()
    page.locator(".professional-tools summary").click()
    page.get_by_role('button',name='回归分析',exact=True).click()
    page.get_by_role('button',name='打开回归模拟队列').click()
    page.get_by_text('回归模拟数据已就绪',exact=True).wait_for()
    def run(name):
        page.get_by_role('button',name='执行回归 · 生成 Sheet').click()
        page.get_by_text('已生成「'+name+'」',exact=True).wait_for()
        page.get_by_role('img',name='回归森林图').wait_for()
    def export(name):
        with page.expect_download() as d:page.get_by_role('button',name='导出 XLSX').click()
        f=Path(tmp)/name;d.value.save_as(f);return load_workbook(f)
    run('Logistic 回归')
    w=export('logistic.xlsx');rows=list(w['Logistic 回归'].values)
    ref=run_regression(req())['table']
    assert rows[1][3:6]==tuple(ref[1][3:6])
    assert abs(rows[2][8]-ref[2][8])<1e-8
    assert w['模拟随访队列'].max_row==241
    w.close()
    page.get_by_role('button',name='返回原表').click()
    page.get_by_label('回归模型').select_option('cox')
    page.get_by_label('事件状态列').select_option('H')
    page.get_by_label('事件值（编码为 1）').select_option('1')
    page.get_by_label('随访时间列').select_option('G')
    run('Cox 回归')
    w=export('cox.xlsx');rows=list(w['Cox 回归'].values);ref=run_regression(req('cox'))['table']
    assert abs(rows[1][8]-ref[1][8])<1e-8;assert abs(rows[1][15]-ref[1][15])<1e-8;w.close()
    page.get_by_role('button',name='返回原表').click()
    page.get_by_label('回归模型').select_option('linear')
    page.get_by_label('连续结局 Y').select_option('F')
    run('线性回归')
    w=export('linear.xlsx');rows=list(w['线性回归'].values);ref=run_regression(req('linear'))['table']
    assert abs(rows[2][6]-ref[2][6])<1e-8;w.close()
    page.get_by_role('button',name='返回原表').click()
    page.get_by_role('button',name='多步骤 Agent').click()
    page.get_by_role('textbox',name='工作流选区').fill('A1:H241')
    page.get_by_role('textbox',name='工作流指令').fill('Logistic 回归 结局 disease 事件 case 连续 OMWI|age 分类 gender=F，并绘制森林图')
    page.get_by_role('button',name='规划并预览').click()
    page.get_by_text('工作流预览（未写入）').wait_for()
    page.get_by_role('img',name='回归森林图').wait_for()
    page.get_by_role('button',name='确认生成 Sheet').click()
    page.get_by_text('已生成 3 个 Agent 结果 Sheet，原表保留。').wait_for()
    w=export('agent.xlsx');assert abs(list(w['Agent Logistic 回归'].values)[2][8]-run_regression(req())['table'][2][8])<1e-8
    w.close();assert not errors,errors
    print('REGRESSION BROWSER PASS')
    browser.close()
