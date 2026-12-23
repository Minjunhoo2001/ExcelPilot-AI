"""Local, transactional workbook history. No original file is overwritten."""
import hashlib
import json
import os
import re
import sqlite3
import zlib
from datetime import datetime, timezone
from pathlib import Path
from contextlib import contextmanager
from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool

router = APIRouter(prefix="/api/projects")
MAX_JSON = 100 * 1024 * 1024
MAX_REVISIONS = 12
MAX_PROJECTS = 200
MAX_STORAGE = 1024 * 1024 * 1024
ID = re.compile(r"[0-9a-f]{32}")

def data_dir():
    custom = os.environ.get("EXCELPILOT_DATA_DIR")
    base = Path(custom) if custom else Path(os.environ.get("LOCALAPPDATA", Path.home()/".local"/"share")) / "ExcelPilotAI"
    return base.expanduser().resolve()

@contextmanager
def db():
    root = data_dir()
    root.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(root/"projects.sqlite3", timeout=15)
    con.row_factory = sqlite3.Row
    try:
        con.execute("PRAGMA foreign_keys=ON")
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA synchronous=FULL")
        con.executescript("""
            CREATE TABLE IF NOT EXISTS projects(
                id TEXT PRIMARY KEY, name TEXT NOT NULL, created TEXT NOT NULL,
                updated TEXT NOT NULL, revision INTEGER NOT NULL,
                sheet_count INTEGER NOT NULL, digest TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS revisions(
                project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                revision INTEGER NOT NULL, created TEXT NOT NULL, name TEXT NOT NULL,
                data BLOB NOT NULL, digest TEXT NOT NULL,
                PRIMARY KEY(project_id,revision)
            );
        """)
        yield con
    finally:
        con.close()

def check_id(pid):
    if not ID.fullmatch(pid):
        raise HTTPException(400,"项目编号无效")

def payload_data(p):
    if not isinstance(p,dict): raise ValueError("项目字段无效")
    snap = p.get("snapshot"); expected = p.get("expected_revision")
    if type(expected) is not int or expected < 0: raise ValueError("版本号无效")
    if not isinstance(snap,dict) or not isinstance(snap.get("id"),str) or not snap["id"]:
        raise ValueError("工作簿快照无效")
    name = snap.get("name")
    if not isinstance(name,str) or not name.strip() or len(name)>100: raise ValueError("工作簿名称无效")
    sheets, order = snap.get("sheets"),snap.get("sheetOrder")
    if not isinstance(sheets,dict) or not isinstance(order,list) or not 1<=len(order)<=50 or any(not isinstance(s,str) for s in order) or len(set(order))!=len(order) or set(order)!=set(sheets):
        raise ValueError("工作表结构无效")
    for sid in order:
        sh=sheets[sid]
        if not isinstance(sh,dict) or sh.get("id")!=sid or not isinstance(sh.get("name"),str) or not isinstance(sh.get("cellData",{}),dict):
            raise ValueError("工作表快照无效")
        if type(sh.get("rowCount")) is not int or not 1<=sh["rowCount"]<=1048576 or type(sh.get("columnCount")) is not int or not 1<=sh["columnCount"]<=16384:
            raise ValueError("工作表尺寸无效")
    active=p.get("active_sheet")
    if active not in order: active=order[0]
    warnings=p.get("warnings",[])
    if not isinstance(warnings,list) or len(warnings)>20 or any(not isinstance(x,str) or len(x)>1000 for x in warnings): raise ValueError("兼容提示无效")
    data={"snapshot":snap,"active_sheet":active,"warnings":warnings}
    encoded=json.dumps(data,ensure_ascii=False,separators=(",",":"),sort_keys=True,allow_nan=False).encode("utf-8")
    if len(encoded)>MAX_JSON: raise HTTPException(413,"快照过大")
    return name,len(order),expected,hashlib.sha256(encoded).hexdigest(),zlib.compress(encoded,5)

def save_project(pid,p):
    check_id(pid)
    try: name,count,expected,digest,blob=payload_data(p)
    except (ValueError,TypeError,KeyError,OverflowError,RecursionError) as exc: raise HTTPException(400,str(exc)[:200]) from exc
    now=datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    with db() as con, con:
        con.execute("BEGIN IMMEDIATE")
        current=con.execute("SELECT * FROM projects WHERE id=?",(pid,)).fetchone()
        if current and current["digest"]==digest:
            return dict(current)
        actual=current["revision"] if current else 0
        if expected!=actual or (not current and expected!=0):
            raise HTTPException(409,"项目已被其他窗口更新或删除。请另存为新项目，避免覆盖。")
        if not current and con.execute("SELECT COUNT(*) FROM projects").fetchone()[0]>=MAX_PROJECTS:
            raise HTTPException(507,"已达到 200 个项目，请删除不需要的项目或导出备份。")
        revision=actual+1
        if current:
            con.execute("UPDATE projects SET name=?,updated=?,revision=?,sheet_count=?,digest=? WHERE id=?",(name,now,revision,count,digest,pid))
        else:
            con.execute("INSERT INTO projects VALUES (?,?,?,?,?,?,?)",(pid,name,now,now,revision,count,digest))
        con.execute("INSERT INTO revisions VALUES (?,?,?,?,?,?)",(pid,revision,now,name,blob,digest))
        con.execute("DELETE FROM revisions WHERE project_id=? AND revision<=?",(pid,revision-MAX_REVISIONS))
        if con.execute("SELECT COALESCE(SUM(length(data)),0) FROM revisions").fetchone()[0]>MAX_STORAGE:
            raise HTTPException(507,"本地项目快照已达 1 GB 上限，请导出备份后删除不需要的项目。")
        return dict(con.execute("SELECT * FROM projects WHERE id=?",(pid,)).fetchone())

@router.get("")
def list_projects():
    with db() as con:
        rows=con.execute("SELECT id,name,created,updated,revision,sheet_count FROM projects ORDER BY updated DESC,id").fetchall()
    return {"projects":[dict(r) for r in rows]}

@router.get("/{pid}/revisions")
def revisions(pid:str):
    check_id(pid)
    with db() as con:
        if not con.execute("SELECT 1 FROM projects WHERE id=?",(pid,)).fetchone(): raise HTTPException(404,"项目不存在")
        rows=con.execute("SELECT revision,created,name FROM revisions WHERE project_id=? ORDER BY revision DESC",(pid,)).fetchall()
    return {"revisions":[dict(r) for r in rows]}

@router.get("/{pid}")
def get_project(pid:str, revision:int|None=None):
    check_id(pid)
    with db() as con:
        project=con.execute("SELECT * FROM projects WHERE id=?",(pid,)).fetchone()
        if project is None: raise HTTPException(404,"项目不存在")
        chosen=revision if revision is not None else project["revision"]
        row=con.execute("SELECT * FROM revisions WHERE project_id=? AND revision=?",(pid,chosen)).fetchone()
    if row is None: raise HTTPException(404,"该历史版本已不存在")
    content=zlib.decompress(row["data"])
    if hashlib.sha256(content).hexdigest()!=row["digest"]: raise HTTPException(500,"项目校验失败，请尝试其他历史版本")
    return {**json.loads(content),"project":dict(project),"loaded_revision":chosen}

@router.put("/{pid}")
async def put_project(pid:str,request:Request):
    if request.headers.get("content-type","").split(";")[0].strip()!="application/json":
        raise HTTPException(415,"必须使用 JSON")
    body=bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body)>MAX_JSON:raise HTTPException(413,"快照过大")
    try: payload=json.loads(body)
    except (ValueError,RecursionError):raise HTTPException(400,"JSON 格式无效")
    return await run_in_threadpool(save_project,pid,payload)

@router.delete("/{pid}")
def delete_project(pid:str,expected_revision:int):
    check_id(pid)
    with db() as con, con:
        con.execute("BEGIN IMMEDIATE")
        current=con.execute("SELECT revision FROM projects WHERE id=?",(pid,)).fetchone()
        if current is None:raise HTTPException(404,"项目不存在")
        if current["revision"]!=expected_revision:raise HTTPException(409,"项目已更新，请刷新列表再删除")
        con.execute("DELETE FROM projects WHERE id=?",(pid,))
    return {"deleted":True}
