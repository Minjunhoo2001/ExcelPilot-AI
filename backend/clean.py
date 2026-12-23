"""Deterministic, bounded spreadsheet cleaning. LLM only proposes a validated operation."""
from datetime import date
from math import isfinite
from statistics import mean, median
from typing import Literal
import json,re,unicodedata
import httpx
from pydantic import BaseModel, Field, StrictStr, StrictInt, StrictFloat, StrictBool
from openpyxl.utils.cell import column_index_from_string,get_column_letter
from .agent import BASE,MODEL,model_status,bounds

Scalar=StrictStr|StrictInt|StrictFloat|StrictBool|None
MAX_CLEAN=200000
class CleanRequest(BaseModel):
    instruction:str=Field(min_length=1,max_length=2000)
    selection:str=Field(max_length=40)
    rows:int=Field(ge=1,le=20000)
    columns:int=Field(ge=1,le=512)
    header:bool=True
    values:list[list[Scalar]]=Field(min_length=1,max_length=20000)
    operation:dict|None=None

class CleanOperation(BaseModel):
    action:Literal["missing","duplicates","deduplicate","trim","upper","lower","fill","mean","median","number","date","sort","filter","clarify"]
    column:str=Field(default="",max_length=120)
    value:Scalar=None
    direction:Literal["asc","desc"]="asc"
    comparator:Literal["eq","ne","gt","gte","lt","lte","contains"]="eq"
    message:str=Field(default="",max_length=1000)

def empty(v): return v is None or isinstance(v,str) and not v.strip()
def key(v): return ("blank",None) if empty(v) else ("bool",v) if isinstance(v,bool) else ("number",v) if isinstance(v,(int,float)) else ("text",v)
def same(a,b): return key(a)==key(b) and (not isinstance(a,str) or a==b)
def parse_value(text):
    t=text.strip()
    if re.fullmatch(r"-?(?:0|[1-9]\d*)(?:\.\d+)?",t):
        n=float(t) if "." in t else int(t)
        if isinstance(n,float) and not isfinite(n): raise ValueError("数值超出范围")
        return n
    if len(t)>=2 and t[0]==t[-1] and t[0] in ('"',"'"): return t[1:-1]
    return t

def numeric(v):
    """Recognize plain numeric text for comparison without changing stored cell type.
    Deliberately exclude leading-zero identifiers and booleans.
    """
    if isinstance(v,bool):return None
    if isinstance(v,(int,float)):return v if not isinstance(v,float) or isfinite(v) else None
    if isinstance(v,str) and re.fullmatch(r"-?(?:0|[1-9]\d*)(?:\.\d+)?",v.strip()):
        try:
            result=parse_value(v)
            return result if isinstance(result,(int,float)) else None
        except (ValueError,OverflowError):return None
    return None

def rules(instruction):
    text=unicodedata.normalize("NFKC",instruction).strip().rstrip("。！")
    simple={
        "检测缺失值":"missing","检查缺失值":"missing","统计缺失值":"missing",
        "查找重复记录":"duplicates","检测重复记录":"duplicates","检查重复值":"duplicates","标记重复记录":"duplicates","查找重复值":"duplicates",
        "删除重复记录":"deduplicate","删除重复行":"deduplicate","去重":"deduplicate",
        "去除首尾空格":"trim","删除首尾空格":"trim","清除首尾空格":"trim",
        "统一为大写":"upper","转为大写":"upper","统一为小写":"lower","转为小写":"lower",
        "转换为数字":"number","数字文本转数值":"number","统一日期格式":"date","日期统一为YYYY-MM-DD":"date",
        "用均值填充缺失值":"mean","用中位数填充缺失值":"median"}
    if text in simple:return CleanOperation(action=simple[text])
    m=re.fullmatch(r"按\s*(.+?)\s*(升序|降序)(?:排序)?",text)
    if m:return CleanOperation(action="sort",column=m[1].strip(),direction="asc" if m[2]=="升序" else "desc")
    m=re.fullmatch(r"按\s*(.+?)\s*(?:列)?(?:去重|删除重复记录)",text)
    if m:return CleanOperation(action="deduplicate",column=m[1].strip())
    m=re.fullmatch(r"用\s*(.+?)\s*填充\s*(.+?)\s*(?:的)?缺失值",text)
    if m:
        value,col=m[1].strip(),m[2].strip()
        if value in {"均值","平均值","中位数"}:return CleanOperation(action="median" if value=="中位数" else "mean",column=col)
        return CleanOperation(action="fill",column=col,value=parse_value(value))
    m=re.fullmatch(r"用\s*(.+?)\s*填充缺失值",text)
    if m:return CleanOperation(action="fill",value=parse_value(m[1]))
    m=re.fullmatch(r"(?:筛选出|筛选|选出|找出)\s*(.+?)\s*(>=|<=|!=|=|>|<|大于等于|小于等于|大于|小于|等于|包含)\s*(.+)",text)
    if m:
        cmp={">=":"gte","<=":"lte","!=":"ne","=":"eq",">":"gt","<":"lt","大于等于":"gte","小于等于":"lte","大于":"gt","小于":"lt","等于":"eq","包含":"contains"}[m[2]]
        criterion=m[3].strip()
        # Common Chinese threshold instructions, e.g. 选出数量大于10的样本.
        if cmp in {"gt","gte","lt","lte"}:
            threshold=re.fullmatch(r"(-?(?:0|[1-9]\d*)(?:\.\d+)?)\s*(?:的)?(?:样本|记录|行|数据)",criterion)
            if threshold:criterion=threshold[1]
        return CleanOperation(action="filter",column=m[1].strip(),comparator=cmp,value=parse_value(criterion))
    return None

def llm_operation(req,cols):
    status=model_status()
    if not status["installed"]:raise ConnectionError(status["message"]+"；也可使用清洗面板的快捷操作。")
    system="""你是 ExcelPilot 数据清洗规划器，只输出 JSON schema。不能执行代码，不能改选区。只支持一个操作。
missing=查缺失, duplicates=查重复, deduplicate=按行去重保留第一条, trim=首尾空格, upper/lower=大小写, fill=指定值填空, mean/median=按列数值填空, number=数字文本转换, date=日期文本转ISO, sort=排序, filter=只读筛选。column 必须是选区内 Excel 列字母，或唯一表头；空表示全部列（sort/filter 必须指定单列）。value 只供 fill/filter；direction asc/desc；comparator eq/ne/gt/gte/lt/lte/contains。已有明确意图直接给操作，不要反问；真正不明确才 clarify。不要返回多个步骤或任何其他动作。"""
    with httpx.Client(timeout=httpx.Timeout(180,connect=4),trust_env=False) as client:
        r=client.post(BASE+"/api/chat",json={"model":MODEL,"stream":False,"think":False,"format":CleanOperation.model_json_schema(),"messages":[{"role":"system","content":system},{"role":"user","content":json.dumps({"instruction":req.instruction,"selection":req.selection,"columns":cols},ensure_ascii=False)}],"options":{"temperature":0,"num_ctx":4096,"num_predict":400}})
        r.raise_for_status()
        return CleanOperation.model_validate_json(r.json()["message"]["content"])

def clean_plan(req):
    c1,r1,c2,r2=bounds(req.selection,req.rows,req.columns)
    width,height=c2-c1+1,r2-r1+1
    if width*height>MAX_CLEAN or len(req.values)!=height or any(len(row)!=width for row in req.values):raise ValueError("选区大小不匹配或超过 200,000 格")
    if any(isinstance(v,float) and not isfinite(v) for row in req.values for v in row):raise ValueError("不支持非有限数值")
    offset=int(req.header)
    if height<=offset:raise ValueError("选区中没有数据行；如不含表头请取消勾选")
    original=[row[:] for row in req.values]
    data=[row[:] for row in original[offset:]]
    cols=[{"column":get_column_letter(c1+i),"header":str(original[0][i] or "")[:120] if req.header else ""} for i in range(width)]
    op=CleanOperation.model_validate(req.operation) if req.operation is not None else rules(req.instruction)
    source="rules"
    if op is None:op=llm_operation(req,cols);source="llm"
    if op.action=="clarify": return {"status":"clarify","message":op.message or "请明确一个清洗操作。","source":source}
    def resolve_col(text):
        text=text.strip()
        if not text:return list(range(width))
        raw=re.sub(r"\s*列$","",text).strip().upper()
        idx=[i for i,c in enumerate(cols) if c["column"]==raw]
        if idx:return idx
        idx=[i for i,c in enumerate(cols) if c["header"]==text]
        if len(idx)!=1:raise ValueError("列不在选区中或表头重名，请使用 Excel 列字母")
        return idx
    indices=resolve_col(op.column)
    if op.action in {"sort","filter"} and len(indices)!=1:raise ValueError("排序或筛选必须指定一列")
    read_only=op.action in {"missing","duplicates","filter"}
    # Multi-column selections represent records. Empty grid rows are not records,
    # particularly the trailing rows left behind by a previous deduplication.
    # A deliberately selected single column may contain genuine missing entries.
    active=[width==1 or not all(empty(v) for v in row) for row in data]
    empty_rows=sum(not x for x in active)
    hits=[]; notes=[]; count=0
    if empty_rows:notes.append(f"跳过 {empty_rows} 个全空记录行，不将其视为缺失记录。")
    if op.action=="missing":
        hits=[{"row":r1+offset+i,"column":get_column_letter(c1+j),"value":v} for i,row in enumerate(data) for j,v in enumerate(row) if active[i] and j in indices and empty(v)]
        count=len(hits);message=f"发现 {count} 个缺失单元格（空白或纯空格）"
    elif op.action in {"duplicates","deduplicate"}:
        seen=set();kept=[]
        for i,row in enumerate(data):
            k=tuple(key(row[j]) for j in indices)
            if all(empty(row[j]) for j in indices):kept.append(row);continue
            if k in seen:hits.append({"row":r1+offset+i,"values":row})
            else:seen.add(k);kept.append(row)
        count=len(hits);message=f"发现 {count} 条重复记录，保留每组第一条"
        if op.action=="deduplicate":
            data=kept+[[None]*width for _ in hits]
            notes.append("仅压缩选区内数据并清空末尾，不删除工作表行；请确保选区包含完整记录的所有列。")
    elif op.action=="sort":
        j=indices[0]
        numbers=[row for i,row in enumerate(data) if active[i] and numeric(row[j]) is not None]
        texts=[row for i,row in enumerate(data) if active[i] and not empty(row[j]) and numeric(row[j]) is None]
        missing=[row for i,row in enumerate(data) if active[i] and empty(row[j])]
        blank_rows=[row for i,row in enumerate(data) if not active[i]]
        reverse=op.direction=="desc"
        data=sorted(numbers,key=lambda row:numeric(row[j]),reverse=reverse)+sorted(texts,key=lambda row:str(row[j]).casefold(),reverse=reverse)+missing+blank_rows
        message=f"按 {cols[j]['column']} 列{'升序' if op.direction=='asc' else '降序'}排序，空白置底"
        notes.append("只移动选区中的整行数据，单元格样式保持在原位置；请选中完整记录列。可识别的数字文本按数值排序（不改变原类型），其他文本及空白置后。")
    elif op.action=="filter":
        j=indices[0]
        def matches(v):
            x=op.value
            if empty(v):return False
            if op.comparator=="contains":return str(x).casefold() in str(v).casefold()
            # A numeric criterion compares canonical numeric strings as numbers.
            # Quoted/text criteria preserve exact text semantics.
            if isinstance(x,(int,float)) and not isinstance(x,bool):
                n=numeric(v)
                if n is None:return op.comparator=="ne"
                return {"eq":n==x,"ne":n!=x,"gt":n>x,"gte":n>=x,"lt":n<x,"lte":n<=x}[op.comparator]
            if op.comparator=="eq":return key(v)==key(x)
            if op.comparator=="ne":return key(v)!=key(x)
            return False
        hits=[{"row":r1+offset+i,"values":row} for i,row in enumerate(data) if active[i] and matches(row[j])]
        count=len(hits);message=f"筛选匹配 {count} / {sum(active)} 行"
        notes.append("筛选结果将复制到独立工作表，原表不变。")
    else:
        if op.action=="fill" and empty(op.value):raise ValueError("请指定非空填充值")
        stats={}
        if op.action in {"mean","median"}:
            for j in indices:
                values=[n for i,row in enumerate(data) if active[i] and (n:=numeric(row[j])) is not None]
                if values:stats[j]=(mean if op.action=="mean" else median)(values)
            if not stats:raise ValueError("所选列没有可用于填充的数值")
        skipped=0
        for i,row in enumerate(data):
            if not active[i]:continue
            for j in indices:
                v=row[j]; new=v
                if op.action in {"trim","upper","lower"} and isinstance(v,str):new=getattr(v,{"trim":"strip","upper":"upper","lower":"lower"}[op.action])()
                elif op.action=="fill" and empty(v):new=op.value
                elif op.action in {"mean","median"} and empty(v) and j in stats:new=stats[j]
                elif op.action=="number" and isinstance(v,str) and not empty(v):
                    x=numeric(v)
                    if x is not None:new=x
                    else:skipped+=1
                elif op.action=="date" and isinstance(v,str) and not empty(v):
                    m=re.fullmatch(r"(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})日?",v.strip())
                    try:new=date(*map(int,m.groups())).isoformat() if m else v
                    except ValueError:new=v
                    if new==v and not re.fullmatch(r"\d{4}-\d{2}-\d{2}",v):skipped+=1
                row[j]=new
        labels={"trim":"去除首尾空格","upper":"统一大写","lower":"统一小写","fill":"指定值填充","mean":"按列均值填充","median":"按列中位数填充","number":"数字文本转换","date":"日期文本统一"}
        message=labels[op.action]
        if skipped:notes.append(f"{skipped} 格无法无歧义转换，保留原值（包括前导零标识符或不明确日期）。")
    after=original[:offset]+data
    changes=[{"cell":f"{get_column_letter(c1+j)}{r1+i}","before":v,"after":after[i][j]} for i,row in enumerate(original) for j,v in enumerate(row) if not same(v,after[i][j])]
    if not read_only:message+=f" · {len(changes)} 格变化"
    return {"status":"report" if read_only or not changes else "preview","message":message,"source":source,"action":op.action,"selection":req.selection,"changed":len(changes),"matches":count,"changes":changes[:200],"hits":hits[:200],"notes":notes,"values":after if not read_only else [],"columns":cols,"result_values":(original[:offset]+[h["values"] for h in hits]) if op.action=="filter" else None}
