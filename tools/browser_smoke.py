"""Optional browser smoke test. Server must be running on localhost:8765.
pip install playwright; python -m playwright install chromium
Set CHROMIUM_PATH if using a system browser.
"""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
from openpyxl import load_workbook

with TemporaryDirectory() as tmp, sync_playwright() as p:
    opts = {"executable_path": os.environ["CHROMIUM_PATH"]} if os.getenv("CHROMIUM_PATH") else {}
    browser=p.chromium.launch(**opts)
    page=browser.new_page(viewport={"width":1440,"height":900},accept_downloads=True)
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.on("dialog",lambda d:d.accept())
    page.goto((os.getenv("EXCELPILOT_TEST_URL","http://127.0.0.1:8765")),wait_until="networkidle")
    page.get_by_text("示例工作簿已就绪",exact=True).wait_for()
    page.wait_for_timeout(1000)
    # Demo C2; canvas geometry derived from actual render. Standard demo layout, 100% zoom.
    box=page.locator("canvas").last.bounding_box()
    assert box and box["width"]>700
    page.mouse.click(box["x"]+320,box["y"]+55)
    page.keyboard.type("130")
    page.keyboard.press("Enter")
    page.wait_for_timeout(700)
    page.get_by_text("说明",exact=True).click()
    page.get_by_text("销售明细",exact=True).click()
    with page.expect_download() as d:
        page.get_by_role("button",name="导出 XLSX").click()
    target=Path(tmp)/"excelpilot-export.xlsx"
    d.value.save_as(target)
    wb=load_workbook(target)
    assert wb.sheetnames==["销售明细","说明"]
    assert wb["销售明细"]["C2"].value==130
    assert wb["销售明细"]["E2"].value=="=C2*D2"
    wb.close()
    page.locator("input[type=file]").set_input_files(str(target))
    page.get_by_text("导入完成：excelpilot-export.xlsx",exact=True).wait_for()
    page.get_by_role("button",name="新建",exact=True).click()
    page.get_by_text("新工作簿已创建",exact=True).wait_for()
    assert not errors,errors
    browser.close()
    print("ALL BROWSER SMOKE TESTS PASSED")
