"""Run ONLY against the explicit mock Ollama server and local backend.
See TEST_REPORT.md; this tests integration, not real-model accuracy.
"""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
from openpyxl import load_workbook

with TemporaryDirectory() as tmp, sync_playwright() as p:
    opts={"executable_path":os.environ["CHROMIUM_PATH"]} if os.getenv("CHROMIUM_PATH") else {}
    browser=p.chromium.launch(**opts)
    page=browser.new_page(viewport={"width":1440,"height":900},accept_downloads=True)
    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    page.on("dialog",lambda d:d.accept())
    page.goto("http://127.0.0.1:8765",wait_until="networkidle")
    page.get_by_text("示例工作簿已就绪",exact=True).wait_for()
    page.locator(".professional-tools summary").click()
    page.get_by_role("button",name="生成 / 填充",exact=True).click()
    page.get_by_text("已连接",exact=True).wait_for()
    page.get_by_role("button",name="将 E 列收入乘以 1.05").click()
    page.get_by_title("发送",exact=True).click()
    page.get_by_text("写入预览",exact=True).wait_for()
    assert "=E7*1.05" in page.locator(".formula-list").inner_text()
    page.get_by_role("button",name="取消",exact=True).click()
    page.get_by_text("已取消，未修改表格。",exact=True).wait_for()
    with page.expect_download() as d: page.get_by_role("button",name="导出 XLSX").click()
    target=Path(tmp)/"cancel.xlsx";d.value.save_as(target)
    wb=load_workbook(target);assert wb["销售明细"]["F2"].value is None;wb.close()
    page.get_by_title("发送",exact=True).click()
    page.get_by_role("button",name="确认写入",exact=True).click()
    page.get_by_text("已写入 6 个公式。请核对计算结果，可使用撤销恢复。",exact=True).wait_for()
    with page.expect_download() as d: page.get_by_role("button",name="导出 XLSX").click()
    target=Path(tmp)/"apply.xlsx";d.value.save_as(target)
    wb=load_workbook(target)
    assert [wb["销售明细"][f"F{i}"].value for i in range(2,8)]==[f"=E{i}*1.05" for i in range(2,8)]
    assert wb["销售明细"]["E2"].value=="=C2*D2";wb.close()
    page.get_by_role("button",name="解释公式",exact=True).click()
    page.get_by_role("button",name="解释这个公式和引用").click()
    page.get_by_title("发送",exact=True).click()
    page.get_by_text("模拟：公式通过销量乘以单价计算收入。",exact=False).wait_for()
    assert not errors,errors
    browser.close()
    print("BROWSER AI MOCK FLOW PASS")
