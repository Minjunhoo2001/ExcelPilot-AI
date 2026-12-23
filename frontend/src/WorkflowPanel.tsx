import {useState,useRef} from 'react';
import {ArrowUpRight, CheckCircle2, LoaderCircle, ListChecks} from 'lucide-react';
import {resultSheet,type Api,type Scalar} from './resultSheet';
import {Plot,type Chart} from './AnalysisPanel';
import {ResearchPlot,type ResearchChart} from './ResearchPanel';
import {ForestPlot,type ForestChart} from './RegressionPanel';
import {EvaluationPlot,type EvaluationChart} from './EvaluationPanel';
import {scalar} from './CleanPanel';
import ReportPanel,{type ReportData,type ReportSnapshot,type ReportAnalysis} from './ReportPanel';
import {resolveDataRange,validateDataRange,selectedData} from './dataRange';
type Log={step:number;action:string;target:string;before:number;after:number;message:string};
type Analysis=ReportAnalysis;
type Preview={status:'preview';selection:string;source:'llm'|'rules';header:boolean;original_rows:number;final_rows:number;width:number;data:Scalar[][];logs:Log[];analyses:Analysis[];report:ReportData;message:string};
type Pending={preview:Preview;wb:string;sheet:string;name:string;selection:string;before:string;instruction:string};
type Link={wb:string;source:string;outputs:{id:string;name:string}[]};
const reportExample='按 disease 生成 Table 1 连续 age|OMWI 分类 gender，Logistic 回归 结局 disease 事件 case 连续 OMWI|age 分类 gender=F，ROC 结局 disease 阳性 case 评分 OMWI 方向 高 阈值 Youden，KM 生存分析 状态 event 事件 1 时间 followup 分组 disease';
const example='删除重复样本，筛选年龄大于 40 岁的记录，按疾病状态分组统计，并绘制柱状图';
const examples=[example,'按 疾病状态 对 指标值 做 Mann-Whitney U','删除重复记录，筛选 年龄 >= 40，按 疾病状态 分组统计 指标值 的均值','筛选 年龄 > 40，计算 年龄 与 指标值 的 Spearman 相关，绘制 指标值 直方图'];
const address=/^\$?[A-Z]{1,3}\$?[1-9]\d{0,5}(:\$?[A-Z]{1,3}\$?[1-9]\d{0,5})?$/;
const text=(v:Scalar)=>v===null?'':String(v);
export default function WorkflowPanel({getApi,ready,onDemo,flash,reportMode=false,workbookName=""}:{getApi:()=>Api|null;ready:boolean;onDemo:()=>Promise<boolean>;flash:(s:string,err?:boolean)=>void;reportMode?:boolean;workbookName?:string}){
  const [target,setTarget]=useState(''),[header,setHeader]=useState(true),[instruction,setInstruction]=useState(''),[working,setWorking]=useState(false),[pending,setPending]=useState<Pending|null>(null),[result,setResult]=useState<Preview|null>(null),[link,setLink]=useState<Link|null>(null),[error,setError]=useState('');
  const [reportSnapshot,setReportSnapshot]=useState<ReportSnapshot|null>(null);
  const locked=useRef(false);
  function reset(){setReportSnapshot(null);setPending(null);setResult(null);setLink(null);setError('');}
  async function preview(){
    if(locked.current||!ready)return;
    locked.current=true;setWorking(true);reset();
    try{
      const wb=getApi()?.getActiveWorkbook();if(!wb)throw new Error('没有活动工作簿');
      const sh=wb.getActiveSheet(),activeRange=wb.getActiveRange();
      const requested=target.trim()||(activeRange&&activeRange.getWidth()*activeRange.getHeight()>1?activeRange.getA1Notation():'');
      const range=resolveDataRange(sh,requested);
      validateDataRange(sh,range);setTarget(range.getA1Notation());
      // Paint the busy indicator before scanning a large selection.
      await new Promise<void>(resolve=>setTimeout(resolve,0));
      if(getApi()?.getActiveWorkbook()?.getId()!==wb.getId()||wb.getActiveSheet().getSheetId()!==sh.getSheetId())throw new Error('工作表已切换，请重新预览');
      const cells=range.getCellDatas(),values=cells.map(row=>row.map(scalar)),before=JSON.stringify(values);
      const id=wb.getId(),sheet=sh.getSheetId();
      const res=await fetch('/api/workflow/preview',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({instruction:instruction.trim(),selection:range.getA1Notation(),rows:Math.min(sh.getMaxRows(),20000),columns:Math.min(sh.getMaxColumns(),512),header,values})});
      const data=await res.json();
      if(!res.ok)throw new Error(typeof data.detail==='string'?data.detail:JSON.stringify(data.detail));
      if(data.status==='clarify')throw new Error(data.message||'请明确指令');
      const active=getApi()?.getActiveWorkbook();
      if(active?.getId()!==id||active.getActiveSheet().getSheetId()!==sheet||JSON.stringify(range.getCellDatas().map(row=>row.map(scalar)))!==before)throw new Error('源表或数据已变化，请重新预览');
      const p=data as Preview;
      setPending({preview:p,wb:id,sheet,name:sh.getSheetName(),selection:range.getA1Notation(),before,instruction:instruction.trim()});
      setResult(p);
    }catch(e){setError(e instanceof Error?e.message:String(e));}finally{locked.current=false;setWorking(false);}
  }
  function apply(){
    if(!pending||locked.current||!ready)return;
    locked.current=true;setError('');
    const wb=getApi()?.getActiveWorkbook();const beforeIds=new Set(wb?.getSheets().map(s=>s.getSheetId())||[]);
    try{
      if(!wb||wb.getId()!==pending.wb||wb.getActiveSheet().getSheetId()!==pending.sheet)throw new Error('请返回原始工作表后确认，或重新预览');
      const range=wb.getActiveSheet().getRange(pending.selection);
      if(range.isPartOfMerge()||JSON.stringify(range.getCellDatas().map(row=>row.map(scalar)))!==pending.before)throw new Error('源数据已变化，请重新预览');
      const p=pending.preview;
      const logRows:Scalar[][]=[['步骤','操作','字段/参数','操作前行数','操作后行数','执行结果'],...p.logs.map(l=>[l.step,l.action,l.target,l.before,l.after,l.message])];
      const tasks=[{name:'Agent 处理结果',rows:p.data,width:p.width,header:p.header},...p.analyses.map(a=>({name:a.name,rows:a.table,width:a.table[0].length,header:true})),{name:'Agent 执行记录',rows:logRows,width:6,header:true}];
      if(wb.getSheets().length+tasks.length>50)throw new Error('生成结果后将超过 50 个 Sheet，请先减少已有工作表');
      if(tasks.some(t=>t.width<1||t.width>512||t.rows.length>20000||t.rows.some(row=>row.length!==t.width||row.some(v=>v!==null&&!['string','number','boolean'].includes(typeof v)))))throw new Error('结果表格式无效');
      const outputs=tasks.map(t=>{const s=resultSheet(wb,t.name,t.rows,t.width,t.header);return {id:s.getSheetId(),name:s.getSheetName()};});
      // Open the analysis (if any), otherwise show processed records.
      wb.setActiveSheet(outputs[p.analyses.length?1:0].id);
      setLink({wb:wb.getId(),source:pending.sheet,outputs});
      if(p.report)setReportSnapshot({report:p.report,analyses:p.analyses,logs:p.logs,original_rows:p.original_rows,final_rows:p.final_rows,source:p.source,selection:pending.selection,sheetName:pending.name,workbookName:workbookName||'工作簿',instruction:pending.instruction,created:new Date().toLocaleString(),sheetNames:outputs.map(o=>o.name)});
      setPending(null);
      flash('已生成 '+outputs.length+' 个 Agent 结果 Sheet，原表保留。');
    }catch(e){
      if(wb&&wb.getId()===pending.wb){for(const sh of wb.getSheets())if(!beforeIds.has(sh.getSheetId()))wb.deleteSheet(sh);if(wb.getSheetBySheetId(pending.sheet))wb.setActiveSheet(pending.sheet);}
      setError(e instanceof Error?e.message:String(e));setPending(null);setResult(null);
    }finally{locked.current=false;}
  }
  function go(id:string){const wb=getApi()?.getActiveWorkbook();if(wb&&link&&wb.getId()===link.wb&&wb.getSheetBySheetId(id))wb.setActiveSheet(id);else setError('结果工作表已不存在');}
  return <div className="clean-controls workflow-controls">
    <button className="clean-demo" disabled={working||!ready} onClick={async()=>{if(await onDemo()){reset();setTarget(reportMode?'A1:H241':'A1:D11');setHeader(true);setInstruction(reportMode?reportExample:example);}}}>{reportMode?'打开科研报告模拟队列':'打开科研工作流示例'} <ArrowUpRight size={14}/></button>
    <label className="field-label">完整数据区域</label><div className="target-row"><input aria-label="工作流选区" value={target} placeholder="留空自动识别整表" disabled={working} onChange={e=>{setTarget(e.target.value);reset();}}/><button disabled={working||!ready} onClick={()=>{try{const wb=getApi()?.getActiveWorkbook();if(wb){setTarget(selectedData(wb));reset();}}catch(e){setError(String(e));}}}>选区</button><button disabled={working||!ready} onClick={()=>{try{const wb=getApi()?.getActiveWorkbook();if(wb){setTarget(selectedData(wb,true));reset();}}catch(e){setError(String(e));}}}>整表</button></div>
    <label className="context-option"><input type="checkbox" checked={header} disabled={working} onChange={e=>{setHeader(e.target.checked);reset();}}/>第一行为表头</label>
    <label className="field-label">任务指令</label><textarea aria-label="工作流指令" maxLength={2000} rows={5} value={instruction} disabled={working} placeholder="例如：去重，筛选年龄大于40，按疾病状态分组统计" onChange={e=>{setInstruction(e.target.value);reset();}}/>
    <details className="workflow-examples"><summary>指令示例（适用于对应模拟表）</summary>{(reportMode?[reportExample,'按 disease 生成 Table 1 连续 age|OMWI 分类 gender','ROC 结局 disease 阳性 case 评分 OMWI 方向 高 阈值 Youden']:examples).map((v,i)=><button disabled={working} key={i} onClick={()=>{setInstruction(v);reset();}}>{v}</button>)}</details>
    <button className="result-button" disabled={!ready||working||!instruction.trim()} onClick={preview}>{working?<><LoaderCircle size={14} className="spin"/> 正在规划并预演…</>:<><ListChecks size={15}/> 规划并预览</>}</button>
    <p className="clean-foot">最多 8 步 · 仅操作副本 · 复杂指令仅向本地模型提供表头</p>
    {error&&<div role="alert" className="reply clean-error">{error}</div>}
    {result&&<div className="plan-card workflow-result">
      <div className="plan-head"><strong>{pending?'工作流预览（未写入）':'工作流完成'}</strong><span>{result.source==='rules'?'本地规则 · 无需模型':'Qwen3 规划 · Python 执行'}</span></div>
      <div className="workflow-metrics"><div><small>原始记录</small><b>{result.original_rows}</b></div><div><small>保留记录</small><b>{result.final_rows}</b></div><div><small>完成步骤</small><b>{result.logs.length}</b></div></div>
      {pending&&<p>{pending.name}!{pending.selection} · 请核对每步的字段及参数。</p>}
      <div className="workflow-steps">{result.logs.map(l=><div className="workflow-step" key={l.step}><CheckCircle2 size={15}/><div><strong>{l.step}. {l.action}</strong><small>{l.target} · {l.before} → {l.after} 行</small><p>{l.message}</p></div></div>)}</div>
      {result.analyses.map((a,i)=><div key={i} className="workflow-analysis"><strong>{a.name}</strong><p>{a.message}</p><div className="workflow-table"><table>{a.table.slice(0,6).map((r,j)=><tbody key={j}><tr>{r.map((v,k)=>j===0?<th key={k}>{text(v)}</th>:<td key={k}>{typeof v==='number'?Number(v.toPrecision(6)):text(v)}</td>)}</tr></tbody>)}</table></div>{a.chart&&(a.chart.kind==='roc'||a.chart.kind==='km'?<EvaluationPlot chart={a.chart}/>:a.chart.kind==='forest'?<ForestPlot chart={a.chart}/>:a.chart.kind==='box'||a.chart.kind==='heatmap'?<ResearchPlot chart={a.chart}/>:<Plot chart={a.chart}/>)}</div>)}
      {pending&&<><p className="clean-note">确认后创建处理结果、分析表和执行记录；原始表不修改。</p><div className="plan-actions"><button onClick={reset}>取消</button><button className="confirm-plan" disabled={!ready} onClick={apply}>{reportMode?'确认生成 Sheet 与报告':'确认生成 Sheet'}</button></div></>}
      {link&&<div className="workflow-links"><button onClick={()=>go(link.source)}>返回原表</button>{link.outputs.map(o=><button key={o.id} onClick={()=>go(o.id)}>{o.name} ↗</button>)}</div>}
    </div>}
    {reportSnapshot&&<ReportPanel key={reportSnapshot.created} snapshot={reportSnapshot} autoScroll={reportMode}/>}
  </div>;
}
