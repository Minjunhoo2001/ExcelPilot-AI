"""Verify independent sheet, chart preview, and XLSX export."""
import os
from tempfile import TemporaryDirectory
from pathlib import Path
from playwright.sync_api import sync_playwright
from openpyxl import load_workbook
with TemporaryDirectory() as tmp,sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
    page=browser.new_page(viewport={"width":1440,"height":900},accept_downloads=True)
    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    page.goto("http://127.0.0.1:8765",wait_until="networkidle")
    page.get_by_text("示例工作簿已就绪",exact=True).wait_for()
    page.locator(".professional-tools summary").click()
    page.get_by_role("button",name="数据分析").click()
    page.get_by_role("textbox",name="分析选区").fill("A1:D7")
    page.get_by_label("分析方法").select_option("group")
    page.get_by_role("textbox",name="分析 X 列").fill("A")
    page.get_by_role("textbox",name="分析 Y 列").fill("C")
    page.get_by_role("button",name="开始分析 · 生成 Sheet").click()
    page.get_by_role("img",name="销量 · 分组均值").wait_for(timeout=10000)
    with page.expect_download() as d:page.get_by_role("button",name="导出 XLSX").click()
    f=Path(tmp)/"analysis.xlsx";d.value.save_as(f)
    w=load_workbook(f)
    assert w["销售明细"]["C2"].value==120
    assert list(w["分析结果"].values)[1]==("Notebook",2,2,260,130,130),list(w["分析结果"].values)
    w.close()
    page.get_by_role("button",name="返回原表").click()
    page.get_by_role("textbox",name="分析选区").fill("A1:E7")
    page.get_by_label("分析方法").select_option("spearman")
    page.get_by_label("选择 X 表头").select_option("D")
    assert page.get_by_role("textbox",name="分析 X 列").input_value()=="D"
    page.get_by_label("选择 Y 表头").select_option("C")
    assert page.get_by_role("textbox",name="分析 Y 列").input_value()=="C"
    # Reproduce exact screenshot range entry, and a mismatched pair.
    page.get_by_role("textbox",name="分析 X 列").fill("D2:D7")
    page.get_by_role("textbox",name="分析 Y 列").fill("C3:C7")
    page.get_by_role("button",name="开始分析 · 生成 Sheet").click()
    page.get_by_role("alert").filter(has_text="行范围不一致").wait_for()
    page.get_by_role("textbox",name="分析 Y 列").fill("C2:C7")
    page.get_by_role("button",name="开始分析 · 生成 Sheet").click()
    page.get_by_text("已生成「分析结果 2」",exact=True).wait_for()
    assert "P=0.02222" in page.locator(".plan-card").inner_text()
    with page.expect_download() as d:page.get_by_role("button",name="导出 XLSX").click()
    f=Path(tmp)/"spearman.xlsx";d.value.save_as(f)
    w=load_workbook(f);row=list(w["分析结果 2"].values)[1]
    assert row[:4]==("Spearman","单价","销量",6),row
    assert abs(row[4]+0.9561828874675149)<1e-10 and abs(row[5]-16/720)<1e-10,row
    assert w["销售明细"]["E2"].value=="=C2*D2"
    w.close()
    page.get_by_role("button",name="返回原表").click()
    # Select cells C2:C7 by dragging in the table, then capture selection.
    box=page.locator("canvas").last.bounding_box()
    page.mouse.move(box["x"]+320,box["y"]+55)
    page.mouse.down();page.mouse.move(box["x"]+320,box["y"]+167,steps=7);page.mouse.up()
    page.get_by_role("button",name="选取 Y 区域").click()
    assert page.get_by_role("textbox",name="分析 Y 列").input_value()=="C2:C7"
    page.get_by_role("button",name="自动选择数值列").click()
    assert page.get_by_role("textbox",name="分析 X 列").input_value()=="C"
    assert page.get_by_role("textbox",name="分析 Y 列").input_value()=="D"
    assert not errors,errors
    browser.close();print("ANALYSIS BROWSER PASS")
