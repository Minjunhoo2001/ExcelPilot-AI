import {useEffect,useRef,useState} from 'react';
import {ArrowUpRight, CheckCircle2, Clock3, FileSpreadsheet, LoaderCircle, Send, Sparkles} from 'lucide-react';
import {resultSheet,type Api,type Scalar,type Workbook} from './resultSheet';
import {scalar} from './CleanPanel';
import {resolveDataRange,validateDataRange,selectedData} from './dataRange';
import ReportPanel,{ReportChartView,type ReportSnapshot,type ReportData,type ReportAnalysis} from './ReportPanel';

type Route={kind:'formula'|'explain'|'workflow'|'clarify';source:'rules'|'llm';instruction:string;target:string;data_selection?:string;report:boolean;message:string};
type Formula={status:'preview'|'explain'|'clarify';source:'rules'|'llm';message:string;selection?:string;formulas:string[][]};
type Turn={instruction:string;selection:string;formula:string;status:'preview'|'explain'|'clarify'};
type Log={step:number;action:string;target:string;before:number;after:number;message:string};
type Preview={status:'preview';source:'rules'|'llm';selection:string;header:boolean;original_rows:number;final_rows:number;width:number;data:Scalar[][];logs:Log[];analyses:ReportAnalysis[];report:ReportData;message:string};
type Scope={wb:string;sheet:string;sheetName:string;selection:string};
type FormulaPending={kind:'formula';scope:Scope;before:string;headers:string;includeHeaders:boolean;data:Formula;overwrite:number;instruction:string};
type WorkflowPending={kind:'workflow';scope:Scope;before:string;data:Preview;formulaCount:number;report:boolean;instruction:string};
type Pending=FormulaPending|WorkflowPending;
type Message={id:number;role:'user'|'assistant';text:string;tool?:string;error?:boolean};
type Link={wb:string;source:string;outputs:{id:string;name:string}[]};
type Range=ReturnType<ReturnType<Workbook['getActiveSheet']>['getRange']>;
const rect=/^\$?[A-Z]{1,3}\$?[1-9]\d{0,5}(:\$?[A-Z]{1,3}\$?[1-9]\d{0,5})?$/;
const title={formula:'公式生成',explain:'公式解释',workflow:'数据工作流',clarify:'任务识别'};
const reportExample='按 disease 生成 Table 1 连续 age|OMWI 分类 gender，Logistic 回归 结局 disease 事件 case 连续 OMWI|age 分类 gender=F，ROC 结局 disease 阳性 case 评分 OMWI 方向 高 阈值 Youden，KM 生存分析 状态 event 事件 1 时间 followup 分组 disease，并生成科研报告';
async function post<T>(url:string,payload:unknown):Promise<T>{
 const res=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
 const data=await res.json();if(!res.ok)throw new Error(typeof data.detail==='string'?data.detail:JSON.stringify(data.detail));return data;
}
function captureData(range:Range){
 const cells=range.getCellDatas(),computed=range.getValues();
 let formulaCount=0;
 const values=cells.map((row,i)=>row.map((c,j)=>{
  if(!c?.f&&!c?.si)return scalar(c);
  formulaCount++;
  const v=computed[i]?.[j];
  if(v===null||v===undefined||typeof v==='string'&&/^#(?:DIV\/0!|VALUE!|REF!|N\/A|NAME\?|NUM!|NULL!|SPILL!|CALC!|ERROR!|GETTING_DATA)/i.test(v)||typeof v==='number'&&!Number.isFinite(v))
    throw new Error('数据区含尚未计算完成或错误的公式，请先修正公式或缩小选区');
  if(typeof v==='number'||typeof v==='string'||typeof v==='boolean')return v;
  throw new Error('公式计算值类型不支持');
 }));
 // Compare both formula text and values. Original workbook is never rewritten by workflow.
 const signature=JSON.stringify([values,cells.map(row=>row.map(c=>c?.f??c?.si??null))]);
 return {values,signature,formulaCount};
}
function format(v:Scalar){return v===null?'':typeof v==='number'?Number(v.toPrecision(6)).toString():String(v);}
export default function AssistantPanel({getApi,ready,workingChanged,flash,workbookName,onDemo}:{getApi:()=>Api|null;ready:boolean;workingChanged:(v:boolean)=>void;flash:(s:string,err?:boolean)=>void;workbookName:string;onDemo:()=>Promise<boolean>}){
 const [messages,setMessages]=useState<Message[]>([]),[prompt,setPrompt]=useState(''),[working,setWorking]=useState(false),[phase,setPhase]=useState('');
 const [target,setTarget]=useState(''),[dataRange,setDataRange]=useState(''),[header,setHeader]=useState(true),[includeHeaders,setIncludeHeaders]=useState(true);
 const [pending,setPending]=useState<Pending|null>(null),[result,setResult]=useState<Preview|null>(null),[links,setLinks]=useState<Link|null>(null);
 const [reportSnapshot,setReportSnapshot]=useState<ReportSnapshot|null>(null),[showReport,setShowReport]=useState(false);
 const memory=useRef<{key:string;turns:Turn[]}>({key:'',turns:[]}),serial=useRef(0),locked=useRef(false),end=useRef<HTMLDivElement>(null),alive=useRef(true);
 useEffect(()=>{alive.current=true;return()=>{alive.current=false}},[]);
 useEffect(()=>{end.current?.scrollIntoView({block:'end',behavior:'auto'});},[messages.length,phase,pending]);
 function say(role:Message['role'],text:string,tool?:string,error=false){setMessages(m=>[...m,{id:++serial.current,role,text,tool,error}].slice(-24));}
 function clear(){
  if(locked.current)return;
  setMessages([]);setTarget('');setDataRange('');setPending(null);setResult(null);setLinks(null);setShowReport(false);setReportSnapshot(null);memory.current={key:'',turns:[]};
 }
 function scope(wb:Workbook,selection:string):Scope{return {wb:wb.getId(),sheet:wb.getActiveSheet().getSheetId(),sheetName:wb.getActiveSheet().getSheetName(),selection};}
 function active(s:Scope){const wb=getApi()?.getActiveWorkbook(),sh=wb?.getActiveSheet();if(!wb||!sh||wb.getId()!==s.wb||sh.getSheetId()!==s.sheet||sh.getSheetName()!==s.sheetName)throw new Error('工作簿或工作表已切换，请在当前表重新提交任务');return {wb,sh};}
 function headersOf(sh:ReturnType<Workbook['getActiveSheet']>,enabled:boolean){return enabled?sh.getRange(0,0,1,Math.min(32,sh.getMaxColumns())).getValues()[0].map(v=>String(v??'').slice(0,120)):[];}
 async function send(instruction=prompt){
  const task=instruction.trim();if(!ready||locked.current||!task||pending)return;
  const wb=getApi()?.getActiveWorkbook();if(!wb)return;
  say('user',task);setPrompt('');
  const current=scope(wb,wb.getActiveRange()?.getA1Notation()||'A1');const sh=wb.getActiveSheet();
  // A report request immediately after a confirmed analysis uses the confirmed snapshot,
  // not a new analysis of the active result table.
  if(/^(?:请|帮我)?\s*(?:生成|制作|输出|整理)(?:一份|一个)?\s*(?:科研|分析|统计)?报告[。！!]?$/u.test(task)&&reportSnapshot&&links?.wb===current.wb&&(links.source===current.sheet||links.outputs.some(o=>o.id===current.sheet))){
   setShowReport(true);say('assistant','已使用上一次确认的统计结果生成报告，不重新修改数据。','科研报告');return;
  }
  setResult(null);setLinks(null);setShowReport(false);setReportSnapshot(null);
  locked.current=true;setWorking(true);workingChanged(true);setPhase('正在识别任务');
  try{
   const rows=Math.min(20000,sh.getMaxRows()),columns=Math.min(512,sh.getMaxColumns()),headers=headersOf(sh,includeHeaders);
   const key=[current.wb,current.sheet].join('|'),history=memory.current.key===key?memory.current.turns:[];
   const route=await post<Route>('/api/assistant/route',{instruction:task,selection:current.selection,target:target.trim().toUpperCase(),rows,columns,sheet_name:current.sheetName,headers,history});
   active(current);if(!alive.current)return;
   if(route.kind==='clarify'){say('assistant',route.message||'此任务需要进一步明确。',title[route.kind]);return;}
   setPhase('已识别：'+title[route.kind]+' · 正在执行预览');
   if(route.kind==='formula'||route.kind==='explain'){
    const requested=route.target;if(!rect.test(requested))throw new Error('公式目标无效');
    const range=sh.getRange(requested);
    if(range.getLastRow()>=rows||range.getLastColumn()>=columns||range.getRow()<0||range.getColumn()<0)throw new Error('公式目标越界');
    if(route.kind==='formula'&&(range.getWidth()*range.getHeight()>500||range.isPartOfMerge()))throw new Error('公式目标最多 500 格，不得包含合并单元格');
    if(route.kind==='explain'&&range.getWidth()*range.getHeight()!==1)throw new Error('解释公式请选择单格');
    const cells=range.getCellDatas(),before=JSON.stringify(cells),hs=JSON.stringify(headers),selection=range.getA1Notation();
    const formulaHistory=history.filter(t=>t.selection===selection);
    const response=await post<Formula>('/api/agent/plan',{mode:route.kind==='formula'?'generate':'explain',instruction:route.instruction,sheet_name:current.sheetName,selection,rows,columns,headers,existing_formula:route.kind==='explain'?range.getFormula():'',history:formulaHistory});
    active(current);if(!alive.current)return;
    if(JSON.stringify(range.getCellDatas())!==before||JSON.stringify(headersOf(sh,includeHeaders))!==hs)throw new Error('目标区域或表头已变化，请重新提交');
    if(response.status==='preview'){
     if(route.kind!=='formula'||response.selection!==selection||response.formulas.length!==range.getHeight()||response.formulas.some(r=>r.length!==range.getWidth()||r.some(f=>typeof f!=='string'||!f.startsWith('='))))throw new Error('返回的公式选区或矩阵无效');
     const overwrite=cells.flat().filter(c=>c?.v!==undefined&&c.v!==null&&c.v!==''||c?.f||c?.p).length;
     setPending({kind:'formula',scope:{...current,selection},before,headers:hs,includeHeaders,data:response,overwrite,instruction:task});
    }
    say('assistant',response.message+(response.status==='preview'?' 请确认目标 '+current.sheetName+'!'+selection+' 后再写入。':''),title[route.kind]+' · '+(response.source==='rules'?'本地规则':'本地模型'));
    memory.current={key,turns:[...formulaHistory,{instruction:task.slice(0,500),selection,formula:response.formulas?.[0]?.[0]||'',status:response.status}].slice(-3)};
   }else{
    // A single selected cell is not a record range; auto-select populated rectangle.
    if(route.data_selection&&dataRange.trim()&&resolveDataRange(sh,dataRange).getA1Notation()!==resolveDataRange(sh,route.data_selection).getA1Notation())throw new Error('指令中的数据区域与手动选区冲突');
    const act=wb.getActiveRange();const selected=route.data_selection||dataRange.trim()||(act&&act.getWidth()*act.getHeight()>1?current.selection:'');
    const range=resolveDataRange(sh,selected);validateDataRange(sh,range);
    if(range.getLastRow()>=rows||range.getLastColumn()>=columns)throw new Error('数据选区超过 20,000 行、512 列');
    const selection=range.getA1Notation();
    await new Promise<void>(r=>setTimeout(r,0));active(current);
    const captured=captureData(range);
    const response=await post<Preview|{status:'clarify';message:string}>('/api/workflow/preview',{instruction:route.instruction,selection,rows,columns,header,values:captured.values});
    active(current);if(!alive.current)return;
    if(captureData(range).signature!==captured.signature)throw new Error('源数据已变化，请重新提交');
    if(response.status==='clarify'){say('assistant',response.message,'数据工作流');return;}
    if(response.selection!==selection)throw new Error('返回的数据选区不匹配');
    setPending({kind:'workflow',scope:{...current,selection},before:captured.signature,data:response,formulaCount:captured.formulaCount,report:route.report,instruction:task});setResult(response);
    say('assistant',[route.message, '已预演 '+response.logs.length+' 步，'+response.original_rows+' → '+response.final_rows+' 条记录。请确认结果。',captured.formulaCount?'结果副本包含 '+captured.formulaCount+' 个公式的计算值；原表公式不变。':''].filter(Boolean).join(' '),'数据工作流 · '+(response.source==='rules'?'本地规则':'本地模型'));
   }
  }catch(e){if(alive.current)say('assistant',e instanceof Error?e.message:String(e),'未执行',true);}
  finally{locked.current=false;if(alive.current){setWorking(false);setPhase('');}workingChanged(false);}
 }
 function apply(){
  if(!pending||!ready||locked.current)return;
  locked.current=true;let created:string[]=[];let original:Workbook|null=null;
  try{
   const {wb,sh}=active(pending.scope);original=wb;const range=sh.getRange(pending.scope.selection);
   if(pending.kind==='formula'){
    if(range.isPartOfMerge()||JSON.stringify(range.getCellDatas())!==pending.before||JSON.stringify(headersOf(sh,pending.includeHeaders))!==pending.headers)throw new Error('目标或表头已变化，请重新提交');
    range.setValues(pending.data.formulas.map(r=>r.map(f=>({f}))));
    if(JSON.stringify(range.getFormulas())!==JSON.stringify(pending.data.formulas))throw new Error('未确认全部公式写入，请检查目标或撤销');
    range.activate();
    say('assistant','已写入 '+pending.data.formulas.flat().length+' 个公式，可撤销。','执行完成');
    flash('已写入公式至 '+pending.scope.selection+'，可撤销。');
   }else{
    validateDataRange(sh,range);if(captureData(range).signature!==pending.before)throw new Error('源数据已变化，请重新提交');
    const p=pending.data,logRows:Scalar[][]=[['步骤','操作','字段/参数','操作前行数','操作后行数','执行结果'],...p.logs.map(l=>[l.step,l.action,l.target,l.before,l.after,l.message])];
    const tasks=[{name:'Agent 处理结果',rows:p.data,width:p.width,header:p.header},...p.analyses.map(a=>({name:a.name,rows:a.table,width:a.table[0].length,header:true})),{name:'Agent 执行记录',rows:logRows,width:6,header:true}];
    if(wb.getSheets().length+tasks.length>50)throw new Error('生成后超过 50 个 Sheet，请减少已有表');
    if(tasks.some(t=>t.width<1||t.width>512||t.rows.length>20000||t.rows.some(r=>r.length!==t.width||r.some(v=>v!==null&&!['string','number','boolean'].includes(typeof v)))))throw new Error('结果表格式无效');
    const beforeIds=new Set(wb.getSheets().map(s=>s.getSheetId()));
    let outputs:{id:string;name:string}[]=[];
    try{outputs=tasks.map(t=>{const s=resultSheet(wb,t.name,t.rows,t.width,t.header);return {id:s.getSheetId(),name:s.getSheetName()};});}
    catch(e){created=wb.getSheets().filter(s=>!beforeIds.has(s.getSheetId())).map(s=>s.getSheetId());throw e;}
    created=outputs.map(o=>o.id);
    wb.setActiveSheet(outputs[p.analyses.length?1:0].id);setTarget('');setDataRange('');
    setLinks({wb:wb.getId(),source:pending.scope.sheet,outputs});
    const snapshot:ReportSnapshot={report:p.report,analyses:p.analyses,logs:p.logs,original_rows:p.original_rows,final_rows:p.final_rows,source:p.source,selection:pending.scope.selection,sheetName:pending.scope.sheetName,workbookName,instruction:pending.instruction,created:new Date().toLocaleString(),sheetNames:outputs.map(o=>o.name)};
    setReportSnapshot(snapshot);setShowReport(pending.report);
    say('assistant','已生成 '+outputs.length+' 个独立 Sheet，原表保留。'+(pending.report?' 科研报告已就绪。':''),'执行完成');
    flash('已生成 '+outputs.length+' 个 Agent 结果 Sheet，原表保留。');
   }
  }catch(e){if(original&&created.length){for(const id of created){const s=original.getSheetBySheetId(id);if(s)original.deleteSheet(s);}if(original.getSheetBySheetId(pending.scope.sheet))original.setActiveSheet(pending.scope.sheet);}say('assistant',e instanceof Error?e.message:String(e),'未完成',true);setResult(null);}
  finally{setPending(null);locked.current=false;}
 }
 function cancel(){setPending(null);setResult(null);say('assistant','已取消预览，未修改工作簿。','已取消');}
 function go(id:string){const wb=getApi()?.getActiveWorkbook();if(wb&&links?.wb===wb.getId()&&wb.getSheetBySheetId(id)){wb.setActiveSheet(id);setDataRange('');setTarget('');}else say('assistant','结果工作表已不存在。','未执行',true);}
 function pickData(whole:boolean){try{const wb=getApi()?.getActiveWorkbook();if(wb)setDataRange(selectedData(wb,whole));}catch(e){say('assistant',String(e),'选区',true);}}
 return <div className="unified-agent">
  <div className="unified-head"><div className="unified-emblem"><Sparkles size={20}/></div><div><strong>直接说你想做什么</strong><small>自动选择 Excel 工具 · 先预览，再确认</small></div><button className="unified-clear" title="清空当前对话" onClick={clear} disabled={working||!!pending||!messages.length}>新对话</button></div>
  <details className="assistant-context"><summary>选区和隐私设置</summary>
   <label className="field-label">公式目标（留空使用当前选区或指令地址）</label><div className="target-row"><input aria-label="统一公式目标" value={target} maxLength={40} disabled={working||!!pending} placeholder="例如 E9" onChange={e=>setTarget(e.target.value)}/><button disabled={working||!!pending||!ready} onClick={()=>setTarget(getApi()?.getActiveWorkbook()?.getActiveRange()?.getA1Notation()||'')}>选区</button></div>
   <label className="field-label">分析数据区（留空自动识别）</label><div className="target-row"><input aria-label="统一数据区域" value={dataRange} maxLength={40} disabled={working||!!pending} placeholder="例如 A1:H241" onChange={e=>setDataRange(e.target.value)}/><button disabled={working||!!pending||!ready} onClick={()=>pickData(false)}>选区</button><button disabled={working||!!pending||!ready} onClick={()=>pickData(true)}>整表</button></div>
   <label className="context-option"><input type="checkbox" checked={header} disabled={working||!!pending} onChange={e=>setHeader(e.target.checked)}/>分析区第一行为表头</label>
   <label className="context-option"><input type="checkbox" checked={includeHeaders} disabled={working||!!pending} onChange={e=>setIncludeHeaders(e.target.checked)}/>提供公式/路由表头给本地模型</label>
  </details>
  {!messages.length&&<div className="assistant-starters"><p>试试这些指令</p>{[['计算 E2:E7 的总收入，写入 E9','公式'],['选出销量大于 100 的记录','筛选'],['按 产品 分组统计 销量 的均值','分组'],[reportExample,'完整科研报告']].map(([task,label])=><button key={label} disabled={working||!ready} onClick={()=>setPrompt(task)}><span>{label==='完整科研报告'?'一键科研报告（模拟队列）':task}</span><ArrowUpRight size={14}/></button>)}<button disabled={working||!ready} className="unified-demo" onClick={()=>void onDemo()}>打开科研模拟队列 <FileSpreadsheet size={14}/></button></div>}
  <div className="assistant-thread" aria-label="统一对话记录">{messages.map(m=><div key={m.id} className={'assistant-message '+m.role+(m.error?' failed':'')}><div className="message-meta">{m.role==='user'?'你':m.tool||'ExcelPilot'}</div><div className="message-text">{m.text}</div></div>)}</div>
  {working&&<div className="reply" role="status"><LoaderCircle size={16} className="spin"/>{phase}</div>}
  {pending?.kind==='formula'&&<div className="plan-card"><div className="plan-head"><strong>公式预览（未写入）</strong><span>{pending.scope.sheetName}!{pending.scope.selection}</span></div><p>{pending.overwrite?'将覆盖 '+pending.overwrite+' 个非空单元格':'目标区域为空'} · {pending.data.formulas.flat().length} 个公式</p><div className="formula-list">{pending.data.formulas.flat().slice(0,20).map((f,i)=><div key={i}><code>{f}</code></div>)}{pending.data.formulas.flat().length>20&&<small>仅显示前 20 个预览公式</small>}</div><div className="plan-actions"><button onClick={cancel}>取消预览</button><button className="confirm-plan" disabled={!ready} onClick={apply}>确认写入</button></div></div>}
  {result&&<div className="plan-card workflow-result"><div className="plan-head"><strong>{pending?.kind==='workflow'?'工作流预览（未写入）':'工作流完成'}</strong></div>{pending?.kind==='workflow'&&<p>{pending.scope.sheetName}!{pending.scope.selection} · 核对数据区域与步骤</p>}
   <div className="workflow-metrics"><div><small>原始</small><b>{result.original_rows}</b></div><div><small>保留</small><b>{result.final_rows}</b></div><div><small>步骤</small><b>{result.logs.length}</b></div></div>
   <div className="workflow-steps">{result.logs.map(l=><div className="workflow-step" key={l.step}><CheckCircle2 size={14}/><div><strong>{l.step}. {l.action}</strong><small>{l.target} · {l.before} → {l.after}</small><p>{l.message}</p></div></div>)}</div>
   {result.analyses.map((a,i)=><div key={i} className="workflow-analysis"><strong>{a.name}</strong><p>{a.message}</p><div className="workflow-table"><table><tbody>{a.table.slice(0,6).map((r,j)=><tr key={j}>{r.map((v,k)=>j===0?<th key={k}>{format(v)}</th>:<td key={k}>{format(v)}</td>)}</tr>)}</tbody></table></div>{a.chart&&<ReportChartView chart={a.chart}/>}</div>)}
   {pending?.kind==='workflow'&&<><p className="clean-note">确认后生成独立结果 Sheet，原表不变。{pending.formulaCount>0?' 结果副本中的公式转为计算值。':''}</p><div className="plan-actions"><button onClick={cancel}>取消预览</button><button className="confirm-plan" disabled={!ready} onClick={apply}>确认生成 Sheet</button></div></>}
  </div>}
  {links&&<div className="workflow-links"><button onClick={()=>go(links.source)}>返回原表</button>{links.outputs.map(o=><button key={o.id} onClick={()=>go(o.id)}>{o.name} ↗</button>)}</div>}
  {reportSnapshot&&!showReport&&<button className="assistant-report" onClick={()=>setShowReport(true)}>基于已确认结果生成科研报告 <ArrowUpRight size={15}/></button>}
  {reportSnapshot&&showReport&&<ReportPanel key={reportSnapshot.created} snapshot={reportSnapshot}/>}
  <div ref={end} className="assistant-end"/>
  <div className="unified-compose"><textarea aria-label="统一AI指令" rows={3} value={prompt} maxLength={2000} disabled={working||!!pending} onChange={e=>setPrompt(e.target.value)} onKeyDown={e=>{if(e.key==='Enter'&&(e.ctrlKey||e.metaKey)){e.preventDefault();void send();}}} placeholder="例如：筛选 age 大于 40 的样本，按 disease 分组统计…"/><div><span><Clock3 size={12}/> 本地执行 · Ctrl+Enter 发送</span><button aria-label="发送统一指令" disabled={working||!!pending||!ready||!prompt.trim()} onClick={()=>void send()}><Send size={17}/></button></div></div>
 </div>
}
