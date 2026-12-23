"""Regression for the user's exact instruction, with Ollama absent."""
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
    page.goto((os.getenv("EXCELPILOT_TEST_URL","http://127.0.0.1:8765")),wait_until="networkidle")
    page.get_by_text("示例工作簿已就绪",exact=True).wait_for()
    page.locator(".professional-tools summary").click()
    page.get_by_role("button",name="生成 / 填充",exact=True).click()
    box=page.locator("canvas").last.bounding_box()
    page.mouse.click(box["x"]+540,box["y"]+217)
    page.keyboard.type("0");page.keyboard.press("Enter")
    page.wait_for_timeout(300)
    page.get_by_role("button",name="计算 E2:E7 的总收入").click()
    page.get_by_title("发送",exact=True).click()
    page.get_by_text("写入预览",exact=True).wait_for()
    assert "=SUM(E2:E7)" in page.locator(".formula-list").inner_text()
    assert "无需模型" in page.locator(".reply").inner_text()
    page.get_by_role("button",name="确认写入",exact=True).click()
    page.get_by_text("已写入 1 个公式。请核对计算结果，可使用撤销恢复。",exact=True).wait_for()
    with page.expect_download() as d: page.get_by_role("button",name="导出 XLSX").click()
    target=Path(tmp)/"sum.xlsx";d.value.save_as(target)
    wb=load_workbook(target);assert wb["销售明细"]["E9"].value=="=SUM(E2:E7)";wb.close()
    assert not errors,errors
    browser.close()
    print("OFFLINE RULES BROWSER REGRESSION PASS")
