from io import BytesIO
from pathlib import Path
from urllib.parse import quote
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
import httpx
from .agent import AgentRequest, model_status, plan
from .bridge import MAX_FILE, from_xlsx, from_delimited, to_xlsx, empty_snapshot, demo_snapshot, cleaning_demo_snapshot, workflow_demo_snapshot, research_demo_snapshot, regression_demo_snapshot
from .clean import CleanRequest, clean_plan
from .analysis import AnalysisRequest, analyze
from .workflow import WorkflowRequest, run_workflow
from .research import ResearchRequest, analyze_research
from .regression import RegressionRequest, run_regression
from .evaluation import EvaluationRequest, run_evaluation
from .report import OrganizeRequest, organize_report
from .projects import router as projects_router
from .assistant import AssistantRequest, route as assistant_route
import numpy as np
import json

app=FastAPI(title="ExcelPilot AI",version="1.0.0")
MAX_JSON=100*1024*1024
app.include_router(projects_router)

@app.get("/api/health")
def health():
    return {"status":"ok","version":"1.0.0","ai_provider":"ollama"}

@app.get("/api/workbooks/new")
def new_workbook():
    return {"snapshot":empty_snapshot(),"warnings":[]}

@app.get("/api/workbooks/demo")
def demo():
    return {"snapshot":demo_snapshot(),"warnings":[]}

@app.post("/api/workbooks/import")
def import_workbook(file: UploadFile=File(...)):
    if not (file.filename or "").lower().endswith((".xlsx",".csv",".tsv")):
        raise HTTPException(400,"支持 .xlsx、.csv、.tsv 文件")
    raw=file.file.read(MAX_FILE+1)
    try:
        snapshot,warnings=(from_xlsx if file.filename.lower().endswith(".xlsx") else from_delimited)(raw,file.filename)
        return {"snapshot":snapshot,"warnings":warnings}
    except ValueError as exc:
        raise HTTPException(400,str(exc)) from exc

from fastapi import Request
@app.post("/api/workbooks/export")
async def export_workbook(request: Request):
    body=bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body)>MAX_JSON: raise HTTPException(413,"工作簿 JSON 过大")
    try:
        payload=json.loads(body)
        raw=to_xlsx(payload["snapshot"])
    except (ValueError,TypeError,KeyError,AttributeError,OverflowError) as exc:
        raise HTTPException(400,f"导出失败：{str(exc)[:200]}") from exc
    from re import sub
    name=sub(r'[\\/:*?"<>|\x00-\x1f]',"_",str(payload.get("filename","Workbook"))).strip(". ")[:100] or "Workbook"
    if not name.lower().endswith(".xlsx"): name+=".xlsx"
    return StreamingResponse(BytesIO(raw),media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition":f"attachment; filename*=UTF-8''{quote(name)}"})

@app.post("/api/assistant/route")
def assistant_route_api(request:AssistantRequest):
    try:return assistant_route(request)
    except httpx.TimeoutException as exc:raise HTTPException(504,"本地任务识别超时") from exc
    except httpx.HTTPError as exc:raise HTTPException(502,"本地 Ollama 请求失败") from exc
    except (ValueError,KeyError,TypeError,IndexError) as exc:raise HTTPException(400,str(exc)[:300]) from exc

@app.get("/api/agent/status")
def agent_status():
    return model_status()

@app.post("/api/agent/plan")
def agent_plan(request: AgentRequest):
    try:
        return plan(request)
    except ConnectionError as exc:
        raise HTTPException(503,str(exc)) from exc
    except httpx.TimeoutException as exc:
        raise HTTPException(504,"模型推理超时，请缩短指令或重试") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(502,"Ollama 请求失败，请检查本地模型服务") from exc
    except (ValueError,TypeError,KeyError,IndexError) as exc:
        raise HTTPException(400,"无法生成安全公式："+str(exc)[:200]) from exc

@app.get("/api/workbooks/cleaning-demo")
def cleaning_demo():
    return {"snapshot":cleaning_demo_snapshot(),"warnings":[]}

@app.post("/api/clean/plan")
def cleaning_plan(request: CleanRequest):
    try:
        return clean_plan(request)
    except ConnectionError as exc:
        raise HTTPException(503,str(exc)) from exc
    except httpx.TimeoutException as exc:
        raise HTTPException(504,"模型推理超时") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(502,"Ollama 请求失败") from exc
    except (ValueError,TypeError,KeyError,IndexError) as exc:
        raise HTTPException(400,str(exc)[:200]) from exc

@app.post("/api/analysis/run")
def analysis_run(request: AnalysisRequest):
    try:return analyze(request)
    except (ValueError,TypeError,OverflowError,ArithmeticError) as exc:raise HTTPException(400,str(exc)[:200]) from exc

@app.get("/api/workbooks/workflow-demo")
def workflow_demo():
    return {"snapshot":workflow_demo_snapshot(),"warnings":[]}

@app.post("/api/workflow/preview")
def workflow_preview(request: WorkflowRequest):
    try:return run_workflow(request)
    except ConnectionError as exc:raise HTTPException(503,str(exc)) from exc
    except httpx.TimeoutException as exc:raise HTTPException(504,"模型推理超时") from exc
    except httpx.HTTPError as exc:raise HTTPException(502,"本地 Ollama 请求失败") from exc
    except (ValueError,TypeError,KeyError,IndexError,ArithmeticError) as exc:raise HTTPException(400,str(exc)[:300]) from exc

@app.get("/api/workbooks/research-demo")
def research_demo():
    return {"snapshot":research_demo_snapshot(),"warnings":[]}

@app.post("/api/research/run")
def research_run(request: ResearchRequest):
    try:return analyze_research(request)
    except (ValueError,TypeError,ArithmeticError,IndexError) as exc:raise HTTPException(400,str(exc)[:300]) from exc

@app.get("/api/workbooks/regression-demo")
def regression_demo():
    return {"snapshot":regression_demo_snapshot(),"warnings":[]}

@app.post("/api/regression/run")
def regression_run(request: RegressionRequest):
    try:return run_regression(request)
    except (ValueError, TypeError, ArithmeticError, IndexError, np.linalg.LinAlgError) as exc:
        raise HTTPException(400,str(exc)[:600]) from exc

@app.post("/api/evaluation/run")
def evaluation_run(request: EvaluationRequest):
    try:return run_evaluation(request)
    except (ValueError, TypeError, ArithmeticError, IndexError, np.linalg.LinAlgError) as exc:
        raise HTTPException(400,str(exc)[:600]) from exc

@app.post("/api/report/organize")
def report_organize(request: OrganizeRequest):
    try:return organize_report(request)
    except ConnectionError as exc:raise HTTPException(503,str(exc)) from exc
    except httpx.TimeoutException as exc:raise HTTPException(504,"本地模型摘要整理超时") from exc
    except httpx.HTTPError as exc:raise HTTPException(502,"本地 Ollama 请求失败") from exc
    except (ValueError,KeyError,TypeError) as exc:raise HTTPException(400,str(exc)[:300]) from exc

dist=Path(__file__).resolve().parents[1]/"frontend"/"dist"
if dist.is_dir(): app.mount("/",StaticFiles(directory=dist,html=True),name="ui")
