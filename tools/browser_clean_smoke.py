"""End-to-end cleaning regression with no Ollama. Start local backend first."""
import os
from tempfile import TemporaryDirectory
from pathlib import Path
from playwright.sync_api import sync_playwright
from openpyxl import load_workbook

with TemporaryDirectory() as tmp,sync_playwright() as p:
    opts={"executable_path":os.environ["CHROMIUM_PATH"]} if os.getenv("CHROMIUM_PATH") else {}
    browser=p.chromium.launch(**opts)
    page=browser.new_page(viewport={"width":1440,"height":900},accept_downloads=True)
    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    page.on("dialog",lambda d:d.accept())
    page.goto("http://127.0.0.1:8765",wait_until="networkidle")
    page.get_by_text("示例工作簿已就绪",exact=True).wait_for()
    page.locator(".professional-tools summary").click()
    page.get_by_role("button",name="数据清洗",exact=True).click()
    page.get_by_role("button",name="打开清洗练习表").click()
    page.get_by_text("清洗练习表已就绪",exact=True).wait_for()
    def run(prompt):
        page.get_by_role("textbox",name="清洗指令").fill(prompt)
        page.get_by_title("执行清洗预览").click()
        page.locator(".clean-result").wait_for(timeout=10000)
        print(prompt, page.locator(".clean-result").inner_text()[:250])
    def export(name):
        with page.expect_download() as d:page.get_by_role("button",name="导出 XLSX").click()
        f=Path(tmp)/name;d.value.save_as(f)
        return load_workbook(f)
    run("检测缺失值")
    assert "3 个缺失单元格" in page.locator(".clean-result").inner_text()
    run("删除重复记录")
    assert "1 条重复记录" in page.locator(".clean-result").inner_text()
    page.get_by_role("button",name="取消",exact=True).click()
    w=export("cancel.xlsx");assert w.active["A4"].value=="002";w.close()
    run("删除重复记录")
    page.get_by_role("button",name="确认清洗").click()
    page.get_by_text("清洗完成：已修改",exact=False).wait_for(timeout=10000)
    w=export("dedup.xlsx");s=w.active
    assert s["A4"].value=="003" and s["A8"].value is None and s["A2"].value=="001";w.close()
    # Non-A1 range, ensure sparse writes use correct absolute indexes.
    page.locator("#clean-target").fill("B2:B7")
    page.get_by_text("选区第 1 行是表头（保留）",exact=True).click()
    run("去除首尾空格");page.get_by_role("button",name="确认清洗").click()
    page.get_by_text("清洗完成：已修改",exact=False).wait_for(timeout=10000)
    w=export("trim.xlsx");s=w.active;assert s["B2"].value=="Alice" and s["A2"].value=="001";w.close()
    # Confirm Univer's undo/redo restores the single cleaning batch.
    box=page.locator("canvas").last.bounding_box()
    page.mouse.click(box["x"]+100,box["y"]+56)
    page.keyboard.press("Control+z");page.wait_for_timeout(350)
    w=export("undo.xlsx");assert w.active["B2"].value==" Alice ";w.close()
    page.mouse.click(box["x"]+100,box["y"]+56)
    page.keyboard.press("Control+y");page.wait_for_timeout(350)
    w=export("redo.xlsx");assert w.active["B2"].value=="Alice";w.close()
    # Exact user workflow: keep original selection including blank dedup tail.
    page.locator("#clean-target").fill("A1:E8")
    page.get_by_text("选区第 1 行是表头（保留）",exact=True).click()
    run("用 0 填充缺失值")
    assert "2 格变化" in page.locator(".clean-result").inner_text()
    page.get_by_role("button",name="确认清洗").click()
    page.get_by_text("清洗完成：已修改",exact=False).wait_for(timeout=10000)
    w=export("fill.xlsx");s=w.active
    assert all(s.cell(8,j).value is None for j in range(1,6))
    assert s["D3"].value==0 and s["D6"].value=="15";w.close()
    run("按 D 列升序排序")
    page.get_by_role("button",name="确认清洗").click()
    page.get_by_text("清洗完成：已修改",exact=False).wait_for(timeout=10000)
    w=export("sort.xlsx");s=w.active
    assert [s.cell(i,4).value for i in range(2,9)]==[0,5,8,12,"15",20,None];w.close()
    run("筛选 D 列 >= 10")
    assert "筛选匹配 3 / 6 行" in page.locator(".clean-result").inner_text()
    page.get_by_text("已生成「筛选结果」",exact=False).wait_for()
    w=export("filtered.xlsx")
    assert w.sheetnames==["待清洗数据","筛选结果"],w.sheetnames
    orig=w["待清洗数据"];out=w["筛选结果"]
    assert [orig.cell(i,4).value for i in range(2,9)]==[0,5,8,12,"15",20,None]
    assert list(out.values)==[("ID","姓名","城市","数量","日期"),*list(orig.values)[4:7]],list(out.values)
    w.close()
    page.get_by_role("button",name="返回原表").click()
    page.get_by_role("textbox",name="筛选值").fill("100")
    page.get_by_role("button",name="筛选并打开新 Sheet").click()
    page.get_by_text("已生成「筛选结果 2」",exact=False).wait_for()
    w=export("zero.xlsx");assert list(w["筛选结果 2"].values)==[("ID","姓名","城市","数量","日期")];w.close()
    assert not errors,errors
    browser.close()
    print("CLEANING BROWSER REGRESSION PASS")
