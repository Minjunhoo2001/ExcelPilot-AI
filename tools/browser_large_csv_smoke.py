"""Actual 3241-row import, whole-row range normalization, workflow, XLSX export."""
import csv,os
from tempfile import TemporaryDirectory
from pathlib import Path
from playwright.sync_api import sync_playwright
from openpyxl import load_workbook
with TemporaryDirectory() as tmp,sync_playwright() as p:
    f=Path(tmp)/'OMWI_mock.csv'
    with f.open('w',encoding='utf-8-sig',newline='') as o:
        wr=csv.writer(o);wr.writerow(['sample_id','age','disease']+[f'feature_{j}' for j in range(21)])
        for i in range(3240):
            j=3238 if i==3239 else i
            wr.writerow([f'S{j:05d}',None if j%10==0 else 30+j%40,'case' if j%2 else 'control']+[j%11]*21)
    expected=[i for i in range(3239) if i%10 and 30+i%40>40]
    browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
    page=browser.new_page(viewport={'width':1440,'height':900},accept_downloads=True)
    page.set_default_timeout(90000)
    page.on('dialog',lambda d:d.accept())
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto((os.getenv("EXCELPILOT_TEST_URL","http://127.0.0.1:8765")),wait_until='networkidle')
    page.get_by_text('示例工作簿已就绪',exact=True).wait_for()
    page.locator(".professional-tools summary").click()
    page.locator('input[type=file]').set_input_files(str(f))
    page.get_by_text('导入完成：OMWI_mock.csv',exact=True).wait_for()
    page.get_by_role('button',name='多步骤 Agent').click()
    page.get_by_role('button',name='整表',exact=True).click()
    field=page.get_by_role('textbox',name='工作流选区')
    assert field.input_value()=='A1:X3241',field.input_value()
    field.fill('1:3241')
    page.get_by_role('textbox',name='工作流指令').fill('删除重复样本，筛选age大于 40 岁的记录，按疾病状态分组统计，并绘制柱状图')
    page.get_by_role('button',name='规划并预览').click()
    page.get_by_text('工作流预览（未写入）',exact=True).wait_for()
    assert field.input_value()=='A1:X3241'
    assert str(len(expected)) in page.locator('.workflow-metrics').inner_text()
    page.get_by_role('button',name='确认生成 Sheet').click()
    page.get_by_text('已生成 3 个 Agent 结果 Sheet，原表保留。',exact=True).wait_for()
    with page.expect_download(timeout=90000) as d:page.get_by_role('button',name='导出 XLSX').click()
    dest=Path(tmp)/'large_result.xlsx';d.value.save_as(dest)
    w=load_workbook(dest,read_only=True)
    assert w['OMWI_mock'].max_row==3241
    assert [r[0] for r in list(w['Agent 处理结果'].values)[1:]]==[f'S{i:05d}' for i in expected]
    assert sum(r[1] for r in list(w['Agent 分组计数'].values)[1:])==len(expected)
    w.close();assert not errors,errors
    browser.close();print('LARGE CSV / 3241 ROWS BROWSER PASS:',len(expected),'matches')
