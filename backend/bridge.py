"""Convert the supported subset of XLSX to/from Univer's sparse workbook model."""
from datetime import date, datetime, time, timedelta
from io import BytesIO
from math import isfinite
from pathlib import PurePath
from uuid import uuid4
from zipfile import ZipFile, BadZipFile
import re

from openpyxl import Workbook, load_workbook
from openpyxl.cell.cell import MergedCell
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter, column_index_from_string
from openpyxl.utils.datetime import to_excel, WINDOWS_EPOCH

MAX_FILE = 20 * 1024 * 1024
MAX_UNPACKED = 160 * 1024 * 1024
MAX_CELLS = 600_000
MAX_ROWS = 20_000
MAX_COLS = 512
MAX_SHEETS = 50
# Univer's CellValueType: STRING=1, NUMBER=2, BOOLEAN=3, FORCE_STRING=4.
def ident():
    return uuid4().hex

def sheet_default(name, sid, rows=100, cols=26):
    return dict(id=sid, name=name, rowCount=rows, columnCount=cols,
                defaultColumnWidth=110, defaultRowHeight=23, cellData={},
                mergeData=[], rowData={}, columnData={}, hidden=0)

def empty_snapshot(name="未命名工作簿"):
    sid = ident()
    return dict(id=ident(), name=name, appVersion="1.6.3", locale="zhCN",
                sheetOrder=[sid], sheets={sid: sheet_default("Sheet1", sid)}, styles={})

def rgb(color):
    if color is not None and color.type == "rgb" and isinstance(color.rgb, str):
        return {"rgb": "#" + color.rgb[-6:]}
    return None

def import_style(cell):
    s = {}
    f = cell.font
    if f.name: s["ff"] = f.name
    if f.sz: s["fs"] = float(f.sz)
    if f.b: s["bl"] = 1
    if f.i: s["it"] = 1
    if f.u: s["ul"] = {"s": 1}
    if f.strike: s["st"] = {"s": 1}
    if rgb(f.color): s["cl"] = rgb(f.color)
    if cell.fill.patternType == "solid" and rgb(cell.fill.fgColor):
        s["bg"] = rgb(cell.fill.fgColor)
    horizontal = {"left": 1, "center": 2, "right": 3, "justify": 4}
    vertical = {"top": 1, "middle": 2, "center": 2, "bottom": 3}
    if cell.alignment.horizontal in horizontal: s["ht"] = horizontal[cell.alignment.horizontal]
    if cell.alignment.vertical in vertical: s["vt"] = vertical[cell.alignment.vertical]
    if cell.alignment.wrap_text: s["tb"] = 3
    if cell.number_format != "General": s["n"] = {"pattern": cell.number_format}
    return s

def safe_zip(raw):
    if len(raw) > MAX_FILE: raise ValueError("文件超过 20 MB")
    try:
        with ZipFile(BytesIO(raw)) as z:
            if len(z.infolist()) > 10000 or sum(i.file_size for i in z.infolist()) > MAX_UNPACKED:
                raise ValueError("解压后的工作簿过大")
            if "[Content_Types].xml" not in z.namelist() or "xl/workbook.xml" not in z.namelist():
                raise ValueError("不是有效的 XLSX 文件")
            return set(z.namelist())
    except BadZipFile as exc:
        raise ValueError("无法读取 XLSX（文件可能损坏或加密）") from exc

def from_xlsx(raw, filename):
    entries = safe_zip(raw)
    warnings = ["导出为新副本：图表、图片、透视表、宏、条件格式、数据验证、批注、边框及主题色等高级内容不保证保留。"]
    try:
        wb = load_workbook(BytesIO(raw), data_only=False, keep_links=False)
    except Exception as exc:
        raise ValueError("无法解析 XLSX：" + str(exc)[:180]) from exc
    if len(wb.worksheets) > MAX_SHEETS: raise ValueError("最多支持 50 个工作表")
    if not wb.worksheets: raise ValueError("没有可编辑的工作表")
    snap = empty_snapshot(PurePath(filename).stem)
    snap["sheetOrder"], snap["sheets"] = [], {}
    # Convert dates to the standard 1900-system Excel serial for interoperable display.
    total = 0
    style_ids = {}
    for ws in wb.worksheets:
        if ws.max_row > MAX_ROWS or ws.max_column > MAX_COLS:
            raise ValueError(f"{ws.title} 超出 v0.1 范围：20,000 行 / 512 列")
        sid = ident()
        sh = sheet_default(ws.title, sid, min(MAX_ROWS, max(100, ws.max_row + 20)), min(MAX_COLS, max(26, ws.max_column + 5)))
        sh["hidden"] = 1 if ws.sheet_state != "visible" else 0
        for cell in ws._cells.values():  # sparse access avoids iterating huge blank rectangles
            if isinstance(cell, MergedCell): continue
            value = cell.value
            if value is None and not cell.has_style: continue
            total += 1
            if total > MAX_CELLS: raise ValueError("非空或带格式的单元格超过 600,000")
            c = {}
            if cell.data_type == "f":
                if not isinstance(value, str): raise ValueError("暂不支持数组/数据表公式，请先另存为普通公式或值")
                c["f"] = value
            elif isinstance(value, bool): c.update(v=int(value), t=3)
            elif isinstance(value, (datetime, date, time, timedelta)): c.update(v=to_excel(value, WINDOWS_EPOCH), t=2)
            elif isinstance(value, (int, float)): c.update(v=value, t=2)
            elif value is not None: c.update(v=str(value), t=1 if cell.data_type == "e" else 4)
            if cell.has_style:
                key = cell.style_id
                if key not in style_ids:
                    style_ids[key] = f"s{key}"
                    snap["styles"][f"s{key}"] = import_style(cell)
                c["s"] = style_ids[key]
            sh["cellData"].setdefault(str(cell.row-1), {})[str(cell.column-1)] = c
        for m in ws.merged_cells.ranges:
            sh["mergeData"].append(dict(startRow=m.min_row-1, endRow=m.max_row-1, startColumn=m.min_col-1, endColumn=m.max_col-1))
        for col, dim in ws.column_dimensions.items():
            start = dim.min or column_index_from_string(col)
            end = min(dim.max or start, MAX_COLS)
            for i in range(start, end+1):
                sh["columnData"][str(i-1)] = dict(w=max(20, round(dim.width*7+5)), hd=int(bool(dim.hidden)))
        for row, dim in ws.row_dimensions.items():
            if row <= MAX_ROWS:
                d = {"hd": int(bool(dim.hidden))}
                if dim.height: d["h"] = round(dim.height*4/3)
                sh["rowData"][str(row-1)] = d
        snap["sheetOrder"].append(sid)
        snap["sheets"][sid] = sh
    wb.close()
    if not any(s["hidden"] == 0 for s in snap["sheets"].values()):
        snap["sheets"][snap["sheetOrder"][0]]["hidden"] = 0
    if any(n.startswith("xl/externalLinks/") for n in entries):
        warnings.append("原文件包含外部工作簿链接，不会保留外部链接关系。")
    return snap, warnings

def style_rgb(s):
    c = s.get("rgb") if isinstance(s, dict) else None
    if isinstance(c, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", c):
        return "FF"+c[1:]
    return None

def apply_style(cell, s):
    if not isinstance(s, dict): return
    if any(k in s for k in ("ff","fs","bl","it","cl","ul","st")):
        size = s.get("fs") or 11
        cell.font = Font(name=s.get("ff") or "Calibri", size=max(1,min(409,float(size))),
                         bold=bool(s.get("bl")), italic=bool(s.get("it")),
                         underline="single" if (s.get("ul") or {}).get("s") else None,
                         strike=bool((s.get("st") or {}).get("s")), color=style_rgb(s.get("cl")))
    bg = style_rgb(s.get("bg"))
    if bg: cell.fill = PatternFill("solid", fgColor=bg)
    n = s.get("n")
    if isinstance(n, dict) and isinstance(n.get("pattern"), str): cell.number_format = n["pattern"]
    cell.alignment = Alignment(horizontal={1:"left",2:"center",3:"right",4:"justify"}.get(s.get("ht")),
                               vertical={1:"top",2:"center",3:"bottom"}.get(s.get("vt")),
                               wrap_text=s.get("tb")==3)

def index(x, limit):
    if not str(x).isdigit() or int(x) >= limit: raise ValueError("单元格坐标超出支持范围")
    return int(x)

def to_xlsx(snap):
    if not isinstance(snap, dict): raise ValueError("无效工作簿")
    order, sheets = snap.get("sheetOrder"), snap.get("sheets")
    if not isinstance(order,list) or not isinstance(sheets,dict) or not 1 <= len(order) <= MAX_SHEETS or len(set(order)) != len(order):
        raise ValueError("无效工作表列表")
    styles = snap.get("styles") or {}
    wb = Workbook()
    wb.remove(wb.active)
    total = 0
    for sid in order:
        sh = sheets[sid]
        name = sh.get("name")
        if not isinstance(name,str) or not name.strip() or len(name)>31 or re.search(r'[\\/*?:\[\]]',name) or name.casefold() in [s.title.casefold() for s in wb.worksheets]:
            raise ValueError("工作表名称无效或重复（Excel 要求 1–31 个字符）")
        ws = wb.create_sheet(name)
        ws.sheet_state = "hidden" if sh.get("hidden") else "visible"
        for r, row in (sh.get("cellData") or {}).items():
            ri = index(r, MAX_ROWS)
            for col, c in row.items():
                ci = index(col, MAX_COLS)
                if not c: continue
                total += 1
                if total > MAX_CELLS: raise ValueError("单元格超过 600,000")
                cell = ws.cell(ri+1, ci+1)
                f, v, t = c.get("f"), c.get("v"), c.get("t")
                if f:
                    if not isinstance(f,str) or not f.startswith("="): raise ValueError("无效公式")
                    cell.value = f
                elif c.get("p") and v is None:
                    # Rich-text editor content is flattened; omit the terminal paragraph marker only.
                    stream = (c["p"].get("body") or {}).get("dataStream","")
                    cell.value = stream.removesuffix("\r\n").removesuffix("\r")
                    cell.data_type = "s"
                elif v is not None:
                    if t==3: cell.value = v is True or v==1 or v=="1" or v=="TRUE"
                    elif t in (1,4) or isinstance(v,str):
                        cell.value = str(v)
                        cell.data_type = "s"  # prevent literal strings starting "=" becoming formulas
                    elif isinstance(v,(int,float,bool)) and isfinite(v): cell.value = v
                    else: raise ValueError("无效单元格值")
                st = c.get("s")
                if isinstance(st,str): st = styles.get(st)
                apply_style(cell, st)
        for m in sh.get("mergeData") or []:
            sr, er = index(m["startRow"], MAX_ROWS), index(m["endRow"], MAX_ROWS)
            sc, ec = index(m["startColumn"], MAX_COLS), index(m["endColumn"], MAX_COLS)
            if er < sr or ec < sc or (er-sr+1)*(ec-sc+1)>MAX_CELLS: raise ValueError("无效合并区域")
            ws.merge_cells(start_row=sr+1,end_row=er+1,start_column=sc+1,end_column=ec+1)
        for r,d in (sh.get("rowData") or {}).items():
            dim=ws.row_dimensions[index(r,MAX_ROWS)+1]
            if d.get("h"): dim.height=max(1,min(409,float(d["h"])*3/4))
            dim.hidden=bool(d.get("hd"))
        for c,d in (sh.get("columnData") or {}).items():
            dim=ws.column_dimensions[get_column_letter(index(c,MAX_COLS)+1)]
            if d.get("w"): dim.width=max(1,min(255,(float(d["w"])-5)/7))
            dim.hidden=bool(d.get("hd"))
    if not any(ws.sheet_state=="visible" for ws in wb.worksheets): wb.worksheets[0].sheet_state="visible"
    out=BytesIO()
    wb.save(out)
    return out.getvalue()

def demo_snapshot():
    s=empty_snapshot("销售分析示例")
    first=s["sheetOrder"][0]
    sh=s["sheets"][first]
    sh["name"]="销售明细"
    s["styles"]["header"]={"bl":1,"bg":{"rgb":"#183F3A"},"cl":{"rgb":"#FFFFFF"}}
    s["styles"]["money"]={"n":{"pattern":"#,##0.00"}}
    data=[["产品","月份","销量","单价","收入"],["Notebook","1月",120,25],["Pen","1月",85,30],["Folder","1月",160,20],
          ["Notebook","2月",140,25],["Pen","2月",92,30],["Folder","2月",180,20]]
    for r,row in enumerate(data):
        sh["cellData"][str(r)]={str(c):({"v":v,"s":"header"} if r==0 else {"v":v}) for c,v in enumerate(row)}
        if r: sh["cellData"][str(r)]["4"]={"f":f"=C{r+1}*D{r+1}","s":"money"}
    sh["cellData"]["8"]={"0":{"v":"总收入","s":"header"},"4":{"f":"=SUM(E2:E7)","s":"money"}}
    second=ident()
    sh2=sheet_default("说明",second)
    sh2["cellData"]={"0":{"0":{"v":"ExcelPilot AI v0.1","s":"header"}},"1":{"0":{"v":"修改销售明细，再点击导出 XLSX。"}}}
    sh2["columnData"]={"0":{"w":360}}
    s["sheetOrder"].append(second); s["sheets"][second]=sh2
    return s

def cleaning_demo_snapshot():
    s=empty_snapshot("数据清洗示例")
    sh=s["sheets"][s["sheetOrder"][0]]
    sh["name"]="待清洗数据"
    s["styles"]["header"]={"bl":1,"bg":{"rgb":"#183F3A"},"cl":{"rgb":"#FFFFFF"}}
    rows=[["ID","姓名","城市","数量","日期"],["001"," Alice ","广州",12,"2026/12/1"],["002","BOB","上海",None,"2026-12-03"],["002","BOB","上海",None,"2026-12-03"],["003","carol","广州",8,"2026年12月4日"],["004","David ","北京",20,"2026/12/5"],["005","Eva",None,"15","2026-12-06"],["006","frank","广州",5,"待确认"]]
    for i,row in enumerate(rows):
        sh["cellData"][str(i)]={str(j):({"v":v,"s":"header"} if i==0 else {"v":v,"t":4} if isinstance(v,str) else {"v":v}) for j,v in enumerate(row) if v is not None}
    sh["columnData"]={"0":{"w":85},"1":{"w":145},"2":{"w":110},"3":{"w":90},"4":{"w":165}}
    return s

def workflow_demo_snapshot():
    s=empty_snapshot("科研工作流示例")
    sh=s["sheets"][s["sheetOrder"][0]]
    sh["name"]="模拟样本"
    s["styles"]["header"]={"bl":1,"bg":{"rgb":"#183F3A"},"cl":{"rgb":"#FFFFFF"}}
    rows=[["样本ID","年龄","疾病状态","指标值"],["S001",34,"健康",0.31],["S002",45,"病例",0.64],["S002",45,"病例",0.64],["S003",52,"病例",0.81],["S004",43,"健康",0.48],["S005",28,"健康",0.22],["S006",61,"病例",0.92],["S007",49,"健康",0.37],["S008",40,"健康",0.41],["S009",67,"病例",0.75]]
    for i,row in enumerate(rows):
        sh["cellData"][str(i)]={str(j):({"v":v,"s":"header"} if i==0 else {"v":v,"t":4} if isinstance(v,str) else {"v":v}) for j,v in enumerate(row)}
    sh["columnData"]={str(j):{"w":120} for j in range(4)}
    return s

def from_delimited(raw,filename):
    """Plain CSV/TSV, never interpreting formulas or dates from text."""
    import csv
    from io import StringIO
    from decimal import Decimal, InvalidOperation
    if len(raw)>MAX_FILE:raise ValueError("文件超过 20 MB")
    if not raw:raise ValueError("空文件")
    encoding=None
    for enc in (("utf-16",) if raw.startswith((b"\xff\xfe",b"\xfe\xff")) else ("utf-8-sig","gb18030")):
        try:text=raw.decode(enc);encoding=enc;break
        except UnicodeError:continue
    if encoding is None or "\x00" in text:raise ValueError("无法识别文本编码，请另存 UTF-8 CSV")
    ext=PurePath(filename).suffix.lower()
    delimiter="\t" if ext==".tsv" else ","
    if ext==".csv":
        try:delimiter=csv.Sniffer().sniff(text[:65536],delimiters=",;\t").delimiter
        except csv.Error:pass
    # Preserve leading zeros, long IDs, formula-like strings, and >15 significant digits.
    def typed(v,header=False):
        if v=="":return None
        if len(v)>32767:raise ValueError("单元格文本超过 XLSX 的 32,767 字符限制")
        if any(ord(c)<32 and c not in "\t\n\r" for c in v):raise ValueError("单元格含不支持的控制字符")
        if not header and re.fullmatch(r'-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?',v):
            try:
                d=Decimal(v)
                if len(d.as_tuple().digits)<=15 and abs(d.adjusted())<=300:
                    n=float(d)
                    if isfinite(n) and (n!=0 or d==0):return {"v":int(n) if n.is_integer() and abs(n)<10**15 else n,"t":2}
            except (InvalidOperation,ValueError,OverflowError):pass
        return {"v":v,"t":4}
    snap=empty_snapshot(PurePath(filename).stem);sid=snap["sheetOrder"][0];sh=snap["sheets"][sid]
    sh["name"]=re.sub(r'[\\/*?:\[\]]',"_",PurePath(filename).stem)[:31].strip("' ") or "Sheet1"
    width=0; height=0; total=0; first_width=None;ragged=False
    try:
        for i,row in enumerate(csv.reader(StringIO(text,newline=""),delimiter=delimiter,strict=True)):
            if i>=MAX_ROWS or len(row)>MAX_COLS:raise ValueError("CSV/TSV 超出 20,000 行 / 512 列")
            height=i+1;width=max(width,len(row))
            if first_width is None:first_width=len(row)
            elif len(row)!=first_width:ragged=True
            for j,v in enumerate(row):
                c=typed(v,i==0)
                if c is not None:
                    total+=1
                    if total>MAX_CELLS:raise ValueError("CSV/TSV 非空单元格超过 600,000")
                    sh["cellData"].setdefault(str(i),{})[str(j)]=c
    except csv.Error as exc:raise ValueError("CSV/TSV 格式错误："+str(exc)) from exc
    if not total:raise ValueError("文件没有有效数据")
    sh["rowCount"]=min(MAX_ROWS,max(100,height+20));sh["columnCount"]=min(MAX_COLS,max(26,width+5))
    warnings=[f"已按 {encoding} / {'Tab' if delimiter==chr(9) else delimiter} 导入文本表；保留编号前导零、长数字及公式样文本；导出为 XLSX 副本。"]
    if ragged:warnings.append("部分记录字段数与首行不同，缺少的字段按空白单元格处理，请核对列对齐。")
    return snap,warnings

def research_demo_snapshot():
    s=empty_snapshot("科研统计模拟数据")
    sh=s["sheets"][s["sheetOrder"][0]];sh["name"]="模拟队列"
    rows=[["sample_id","disease","age","gender","OMWI","followup"],
          ["S001","healthy",25,"F",.72,.77],["S002","healthy",32,"M",.65,.70],["S003","healthy",35,"F",.81,.83],
          ["S004","healthy",41,"M",.68,.71],["S005","healthy",47,"F",.78,.79],["S006","healthy",None,"F",.73,.75],
          ["S007","case",45,"F",.43,.49],["S008","case",52,"M",.32,.42],["S009","case",49,"M",.38,.44],
          ["S010","case",60,"F",.28,.36],["S011","case",55,"M",.35,None],["S012","case",63,None,.25,.32]]
    s["styles"]["header"]={"bl":1,"bg":{"rgb":"#183F3A"},"cl":{"rgb":"#FFFFFF"}}
    for i,row in enumerate(rows):
        sh["cellData"][str(i)]={str(j):({"v":v,"s":"header","t":4} if i==0 else {"v":v,"t":4} if isinstance(v,str) else {"v":v,"t":2}) for j,v in enumerate(row) if v is not None}
    sh["columnData"]={str(j):{"w":125} for j in range(6)}
    return s

def regression_demo_snapshot():
    # Fully simulated, reproducible data, deliberately overlapping outcome groups.
    import numpy as np
    rng=np.random.default_rng(42);n=240
    age=rng.integers(25,76,n);sex=rng.choice(['F','M'],n);score=rng.normal(0,1,n)
    risk=-.5+.035*(age-50)+.65*score+.35*(sex=='M')
    disease=np.where(rng.random(n)<1/(1+np.exp(-risk)),'case','healthy')
    marker=1.8+.07*age+.8*score+.6*(sex=='M')+rng.normal(0,1,n)
    event_time=rng.exponential(20/np.exp(.45*score+.025*(age-50)+.25*(sex=='M')))
    censor=rng.uniform(5,40,n);duration=np.maximum(.1,np.round(np.minimum(event_time,censor),1));event=(event_time<=censor).astype(int)
    s=empty_snapshot("回归分析模拟数据");sh=s["sheets"][s["sheetOrder"][0]];sh["name"]="模拟随访队列"
    data=[['sample_id','disease','age','gender','OMWI','marker','followup','event']]
    for i in range(n):data.append([f'S{i+1:03d}',str(disease[i]),None if i%53==0 else int(age[i]),str(sex[i]),round(float(score[i]),4),round(float(marker[i]),4),float(duration[i]),int(event[i])])
    s["styles"]["header"]={"bl":1,"bg":{"rgb":"#183F3A"},"cl":{"rgb":"#FFFFFF"}}
    for i,row in enumerate(data):
        sh["cellData"][str(i)]={str(j):({"v":v,"s":"header","t":4} if i==0 else {"v":v,"t":4 if isinstance(v,str) else 2}) for j,v in enumerate(row) if v is not None}
    sh["columnData"]={str(j):{"w":125} for j in range(8)};sh["rowCount"]=max(300,len(data)+20)
    return s
