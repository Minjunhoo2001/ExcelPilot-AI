import React, {useEffect,useRef,useState} from 'react';
import {createRoot} from 'react-dom/client';
import {createUniver, LocaleType, mergeLocales} from '@univerjs/presets';
import {UniverSheetsCorePreset} from '@univerjs/preset-sheets-core';
import zhCN from '@univerjs/preset-sheets-core/locales/zh-CN';
import type {IWorkbookData} from '@univerjs/core';
import '@univerjs/preset-sheets-core/lib/index.css';
import {PanelRightClose,PanelRightOpen, Plus, FolderOpen, Download, FileSpreadsheet, Sparkles, ArrowUpRight, CheckCircle2, AlertCircle, LoaderCircle, Send, Database, CircleHelp, RefreshCw, Archive, Save} from 'lucide-react';
import './style.css';
import CleanPanel from './CleanPanel';
import AnalysisPanel from './AnalysisPanel';
import WorkflowPanel from './WorkflowPanel';
import ResearchPanel from './ResearchPanel';
import RegressionPanel from './RegressionPanel';
import EvaluationPanel from './EvaluationPanel';
import ProjectPanel from './ProjectPanel';
import AssistantPanel from './AssistantPanel';
import {useProjects,projectRequest,projectId,type Project,type ProjectData} from './projects';

type WorkbookResponse = {snapshot:IWorkbookData;warnings:string[];active_sheet?:string};
type AgentStatus={connected:boolean;installed:boolean;model:string;message:string};
type AgentResponse={status:'preview'|'explain'|'clarify';message:string;model:string;source?:'rules'|'llm';elapsed_ms?:number;selection?:string;formulas:string[][]};
type AgentTurn={instruction:string;selection:string;formula:string;status:'preview'|'explain'|'clarify'};
type Pending={data:AgentResponse;startRow:number;startColumn:number;workbookId:string;sheetId:string;sheetName:string;target:string;before:string;headers:string;overwrite:number;old:string[][]};
type Api = ReturnType<typeof createUniver>['univerAPI'];
async function request<T>(url:string, options?:RequestInit):Promise<T>{
  const response=await fetch(url,options);
  if(!response.ok){
    const err=await response.json().catch(()=>({detail:response.statusText}));
    throw new Error(typeof err.detail==='string'?err.detail:JSON.stringify(err.detail));
  }
  return response.json();
}

function columnLabel(index:number){let name='';for(let n=index+1;n>0;n=Math.floor((n-1)/26))name=String.fromCharCode(65+(n-1)%26)+name;return name;}

function App(){
  const editor=useRef<HTMLDivElement>(null), api=useRef<Api|null>(null), fileInput=useRef<HTMLInputElement>(null);
  const [name,setName]=useState('销售分析示例');
  const nameRef=useRef(name),warningsRef=useRef<string[]>([]);
  const [projectPanel,setProjectPanel]=useState(false);
  const [busy,setBusy]=useState(true),[ready,setReady]=useState(false);
  const [warnings,setWarnings]=useState<string[]>([]),[message,setMessage]=useState('正在初始化本地工作区…'),[error,setError]=useState(false);
  const [panel,setPanel]=useState(true),[prompt,setPrompt]=useState(''),[reply,setReply]=useState(''),[thinking,setThinking]=useState(false);
  const [help,setHelp]=useState(false);
  const [online,setOnline]=useState(false);
  const [model,setModel]=useState<AgentStatus|null>(null),[checking,setChecking]=useState(false);
  const [epoch,setEpoch]=useState(0);
  const [mode,setMode]=useState<'assistant'|'generate'|'explain'|'clean'|'analysis'|'workflow'|'research'|'regression'|'evaluation'|'report'>('assistant'),[target,setTarget]=useState('');
  const memory=useRef<{key:string;turns:AgentTurn[]}>({key:'',turns:[]});
  const [remember,setRemember]=useState(true),[historyCount,setHistoryCount]=useState(0);
  const [includeHeaders,setIncludeHeaders]=useState(true),[pending,setPending]=useState<Pending|null>(null);
  function capture(){
    const wb=api.current?.getActiveWorkbook();if(!wb)return null;
    const snapshot=wb.save();snapshot.name=nameRef.current.trim()||'未命名工作簿';
    return {snapshot,warnings:warningsRef.current,active_sheet:wb.getActiveSheet().getSheetId()};
  }
  const projects=useProjects(capture);
  async function saveLocal(){
    (document.activeElement as HTMLElement)?.blur();
    await new Promise<void>(resolve=>requestAnimationFrame(()=>resolve()));
    const ok=await projects.flush(true);
    if(ok)flash('工作簿已保存至本地项目。');else flash('本地保存未完成，请查看顶部状态或另存副本。',true);
    return ok;
  }
  async function saveCopy(){
    setBusy(true);try{if(await projects.fork())flash('已另存为独立本地项目。');else flash('另存失败，请导出 XLSX 备份。',true);}finally{setBusy(false);}
  }
  async function checkModel(){
    setChecking(true);
    try{setModel(await request<AgentStatus>('/api/agent/status'));}
    catch{setModel({connected:false,installed:false,model:'qwen3:4b',message:'本地服务连接失败，请重试。'});}
    finally{setChecking(false);}
  }
  function headersOf(sh:ReturnType<NonNullable<ReturnType<Api['getActiveWorkbook']>>['getActiveSheet']>){
    return sh.getRange(0,0,1,Math.min(32,sh.getMaxColumns())).getValues()[0].map(v=>String(v??'').slice(0,120));
  }
  function flash(msg:string,fail=false){setMessage(msg);setError(fail);}
  function activate(data:WorkbookResponse,project?:Project,saveInitially=false){
    if(!api.current) throw new Error('编辑器未初始化');
    const existing=api.current.getActiveWorkbook();
    // Create before disposing: keeps the editor attached to a valid workbook.
    if(existing?.getId()===data.snapshot.id)data.snapshot={...data.snapshot,id:projectId()};
    const wb=api.current.createWorkbook(data.snapshot);
    if(data.active_sheet&&wb.getSheetBySheetId(data.active_sheet))wb.setActiveSheet(data.active_sheet);
    if(existing&&existing.getId()!==data.snapshot.id) api.current.disposeUnit(existing.getId());
    nameRef.current=data.snapshot.name;warningsRef.current=data.warnings;setName(data.snapshot.name);
    setWarnings(data.warnings);
    const content=capture();if(content)projects.attach(content,project,saveInitially);
    setEpoch(v=>v+1);setReady(true);setReply('');setPending(null);setTarget('');memory.current={key:'',turns:[]};setHistoryCount(0);
  }
  useEffect(()=>{
    if(!editor.current) return;
    const host=document.createElement('div');
    host.style.cssText='width:100%;height:100%;';
    editor.current.appendChild(host);
    const {univer,univerAPI}=createUniver({
      locale:LocaleType.ZH_CN,
      locales:{[LocaleType.ZH_CN]:mergeLocales(zhCN)},
      presets:[UniverSheetsCorePreset({container:host})],
    });
    api.current=univerAPI;
    void checkModel();
    let alive=true;
    const subscription=univerAPI.addEvent(univerAPI.Event.CommandExecuted,event=>{if(event.type===2)projects.schedule();});
    async function startup(){
      try{
        const list=await projectRequest<{projects:Project[]}>('');
        if(list.projects.length){const data=await projectRequest<ProjectData>('/'+list.projects[0].id);if(!alive)return;activate(data,data.project);flash('已恢复最近项目：'+data.project.name);}
        else{const data=await request<WorkbookResponse>('/api/workbooks/demo');if(!alive)return;activate(data);flash('示例工作簿已就绪');}
        setOnline(true);
      }catch(e){if(alive){flash('启动恢复失败：'+String(e),true);try{const data=await request<WorkbookResponse>('/api/workbooks/demo');if(alive)activate(data);}catch{}}}
      finally{if(alive)setBusy(false);}
    }
    void startup();
    return()=>{alive=false;subscription.dispose();api.current=null;queueMicrotask(()=>{univer.dispose();host.remove();});};
  },[]);
  async function beforeSwitch(){
    projects.suspend(true);
    if(!ready)return true;
    (document.activeElement as HTMLElement)?.blur();
    await new Promise<void>(resolve=>requestAnimationFrame(()=>resolve()));
    if(await projects.flush())return true;
    flash('当前工作簿未能保存。请先另存为新项目或导出 XLSX，再处理保存异常。',true);return false;
  }
  async function openProject(p:Project,revision?:number){
    if(busy||thinking)return false;setBusy(true);
    try{if(!await beforeSwitch())return false;
      const data=await projectRequest<ProjectData>('/'+p.id+(revision===undefined?'':'?revision='+revision));
      if(revision===undefined){activate(data,data.project);flash('已打开项目：'+data.project.name);}
      else{data.snapshot={...data.snapshot,id:projectId(),name:(data.snapshot.name.slice(0,73)+' · 恢复 v'+revision)};activate(data,undefined,true);if(!await projects.flush(true)){flash('恢复副本未保存，请重试本地保存。',true);return false;}flash('已恢复为独立项目，原项目不变。');}
      return true;
    }catch(e){flash(String(e),true);return false;}finally{setBusy(false);projects.suspend(false);}
  }
  async function load(which:'new'|'demo'|'cleaning-demo'|'workflow-demo'|'research-demo'|'regression-demo'){
    if(busy||thinking)return false;
    setBusy(true);
    try{
      if(!await beforeSwitch())return false;
      activate(await request<WorkbookResponse>('/api/workbooks/'+which),undefined,which==='new');
      flash(which==='demo'?'示例工作簿已就绪':which==='cleaning-demo'?'清洗练习表已就绪':which==='workflow-demo'?'科研工作流示例已就绪':which==='research-demo'?'科研统计模拟数据已就绪':which==='regression-demo'?'回归模拟数据已就绪':'新工作簿已创建');setOnline(true);return true;
    }catch(e){flash(String(e),true);return false;}finally{setBusy(false);projects.suspend(false);}
  }
  async function open(file:File){
    if(busy||thinking)return;
    setBusy(true);
    try{
      if(!await beforeSwitch())return;
      const form=new FormData();form.append('file',file);
      activate(await request<WorkbookResponse>('/api/workbooks/import',{method:'POST',body:form}),undefined,true);
      setOnline(true);flash('导入完成：'+file.name);
    }catch(e){flash(String(e),true);}finally{setBusy(false);projects.suspend(false);}
  }
  async function save(){
    const wb=api.current?.getActiveWorkbook();
    if(!wb||busy)return;
    // A toolbar click blurs the in-cell editor; wait one frame so its commit completes.
    setBusy(true);
    try{
      await new Promise<void>(resolve=>requestAnimationFrame(()=>resolve()));
      const response=await fetch('/api/workbooks/export',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({snapshot:wb.save(),filename:name})});
      if(!response.ok){const err=await response.json();throw new Error(err.detail||'导出失败');}
      const url=URL.createObjectURL(await response.blob());
      const link=document.createElement('a');link.href=url;link.download=(name.trim()||'Workbook').replace(/[\\/:*?"<>|]/g,'_')+'.xlsx';link.click();
      setTimeout(()=>URL.revokeObjectURL(url),10000);
      flash('XLSX 副本已生成，请查看浏览器下载记录。');setOnline(true);
    }catch(e){flash(String(e),true);}finally{setBusy(false);}
  }
  async function ask(){
    if(!prompt.trim()||thinking||!ready)return;
    setThinking(true);setReply('');setPending(null);
    try{
      const wb=api.current?.getActiveWorkbook();
      if(!wb)throw new Error('没有活动工作簿');
      const sh=wb.getActiveSheet();
      const requested=target.trim().toUpperCase() || wb.getActiveRange()?.getA1Notation().toUpperCase() || 'A1';
      if(!/^\$?[A-Z]{1,3}\$?[1-9][0-9]{0,5}(:\$?[A-Z]{1,3}\$?[1-9][0-9]{0,5})?$/.test(requested))throw new Error('请输入 A1 或 E2:E7 形式的区域');
      const range=sh.getRange(requested);
      if(range.getLastRow()>=sh.getMaxRows()||range.getLastColumn()>=sh.getMaxColumns()||range.getRow()<0||range.getColumn()<0)throw new Error('目标区域超出当前 Sheet');
      if(mode==='generate' && (range.getWidth()*range.getHeight()>500||range.isPartOfMerge()))throw new Error('单次最多填充 500 格，且不能包含合并单元格');
      if(mode==='explain' && range.getWidth()*range.getHeight()!==1)throw new Error('解释公式时请选择一个单元格');
      const selection=range.getA1Notation();
      const headers=includeHeaders?headersOf(sh):[];
      const cells=mode==='generate'?range.getCellDatas():[];
      const old=cells.map(row=>row.map(c=>String(c?.f??c?.v??(c?.p?'富文本':''))));
      const overwrite=old.flat().filter(x=>x!=='').length;
      const before=JSON.stringify(cells),headerSig=JSON.stringify(headers);
      const ids={workbookId:wb.getId(),sheetId:sh.getSheetId(),sheetName:sh.getSheetName()};
      const contextKey=[ids.workbookId,ids.sheetId,mode,selection].join('|');
      const history=remember&&memory.current.key===contextKey?memory.current.turns:[];
      const data=await request<AgentResponse>('/api/agent/plan' ,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({mode:mode==='explain'?'explain':'generate',instruction:prompt.trim(),sheet_name:sh.getSheetName(),selection,rows:Math.min(20000,sh.getMaxRows()),columns:Math.min(512,sh.getMaxColumns()),headers,existing_formula:mode==='explain'?range.getFormula():'',history})});
      const current=api.current?.getActiveWorkbook();
      if(current?.getId()!==ids.workbookId||current.getActiveSheet().getSheetId()!==ids.sheetId){setReply('工作表已切换，请重新生成。');return;}
      if(remember){memory.current={key:contextKey,turns:[...history,{instruction:prompt.trim().slice(0,500),selection,formula:data.formulas?.[0]?.[0]||'',status:data.status}].slice(-3) as AgentTurn[]};setHistoryCount(memory.current.turns.length);}
      if(data.source==='llm')setModel({connected:true,installed:true,model:data.model,message:'模型已就绪'});
      setReply(data.message+(data.source==='rules'?' · 快速公式（无需模型）':'')+(data.elapsed_ms!==undefined?' · '+(data.elapsed_ms/1000).toFixed(1)+'s':''));
      if(data.status==='preview'){
        if(data.selection!==selection||data.formulas.length!==range.getHeight()||data.formulas.some(row=>row.length!==range.getWidth()||row.some(f=>typeof f!=='string'||!f.startsWith('='))))throw new Error('预览返回范围不匹配');
        setPending({data,...ids,target:selection,before,headers:headerSig,overwrite,old,startRow:range.getRow(),startColumn:range.getColumn()});
      }
    }catch(e){setReply(String(e));}finally{setThinking(false);}
  }
  function applyPlan(){
    if(!pending)return;
    try{
      const wb=api.current?.getActiveWorkbook(),sh=wb?.getActiveSheet();
      if(!wb||!sh||wb.getId()!==pending.workbookId||sh.getSheetId()!==pending.sheetId||sh.getSheetName()!==pending.sheetName)throw new Error('工作表已切换或重命名，请重新生成');
      const range=sh.getRange(pending.target);
      if(range.isPartOfMerge()||JSON.stringify(range.getCellDatas())!==pending.before||JSON.stringify(includeHeaders?headersOf(sh):[])!==pending.headers)throw new Error('目标区域或表头已发生变化，请重新生成');
      // One batch command, preserving existing styles; Univer undo handles the write.
      range.setValues(pending.data.formulas.map(row=>row.map(f=>({f}))));
      const written=range.getFormulas();
      if(JSON.stringify(written)!==JSON.stringify(pending.data.formulas))throw new Error('未能确认所有公式已写入，请检查目标区域或撤销');
      const count=pending.data.formulas.flat().length;
      flash('已写入 '+count+' 个公式至 '+pending.target+'，可撤销。');
      setReply('已写入 '+count+' 个公式。请核对计算结果，可使用撤销恢复。');
      setPending(null);
    }catch(e){setReply(String(e));setPending(null);}
  }
  useEffect(()=>{
    function handler(e:KeyboardEvent){if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='s'){e.preventDefault();(document.activeElement as HTMLElement)?.blur();if(!busy&&ready)void saveLocal();}}
    window.addEventListener('keydown',handler);
    return()=>window.removeEventListener('keydown',handler);
  });
  return <div className="app">
    <header className="topbar">
      <div className="brand"><div className="logo"><FileSpreadsheet size={24}/><span className="logo-dot"/></div><div><strong>Excel<span>Pilot</span></strong><small>AI WORKSPACE</small></div></div>
      <div className="docTitle"><FileSpreadsheet size={17}/><input aria-label="工作簿文件名" maxLength={100} value={name} onChange={e=>{nameRef.current=e.target.value;setName(e.target.value);projects.schedule();}}/><span className="version">v1.0.0</span></div>
      <div className="top-actions"><button className="plain" onClick={()=>setHelp(true)} title="帮助"><CircleHelp size={18}/><span>帮助</span></button><button className="panel-toggle" onClick={()=>setPanel(p=>!p)}>{panel?<PanelRightClose size={18}/>:<PanelRightOpen size={18}/>}<span>AI 助手</span></button></div>
    </header>
    <div className="commandbar">
      <div className="tools"><button disabled={busy} onClick={()=>load('new')}><Plus size={18}/>新建</button><button disabled={busy} onClick={()=>fileInput.current?.click()}><FolderOpen size={18}/>打开 Excel / CSV</button><input type="file" accept=".xlsx,.csv,.tsv" ref={fileInput} hidden onChange={e=>{const f=e.target.files?.[0];e.target.value='';if(f)void open(f);}}/><span className="separator"/><button disabled={busy||!ready} onClick={saveLocal}><Save size={17}/>本地保存</button><button disabled={busy||!ready} onClick={save} className="primary"><Download size={17}/>导出 XLSX</button></div>
      <div className="righttools"><button className="project-nav" disabled={busy||thinking} onClick={()=>setProjectPanel(true)}><Archive size={17}/>本地项目</button><button disabled={busy} className="demo" onClick={()=>load('demo')}>示例工作簿 <ArrowUpRight size={15}/></button><span className="local"><i className={online?'on':''}/>{online?'本地服务':'未连接'}</span></div>
    </div>
    {warnings.length>0&&<div className="warning"><AlertCircle size={16}/><span>{warnings.join(' ')}</span><button onClick={()=>setWarnings([])} aria-label="关闭兼容提示">×</button></div>}
    <main>
      <section className="sheet-area"><div className="editor" ref={editor}/>{busy&&<div className="loading"><LoaderCircle size={24} className="spin"/> 正在处理工作簿…</div>}</section>
      {panel&&<aside>
        <div className="aside-top"><div className="spark"><Sparkles size={20}/></div><div><h2>AI Assistant</h2><p>{model?.model||'qwen3:4b'}</p></div><button className={'model-state '+(model?.installed?'connected':'')} onClick={checkModel} disabled={checking} title="刷新 Ollama 状态"><RefreshCw size={13} className={checking?'spin':''}/>{checking?'检测中':model?.installed?'已连接':'未就绪'}</button></div>
        <div className="aside-body">
          {!model?.installed&&<div className="model-notice"><AlertCircle size={15}/><span>{model?.message||'正在检查本地 Ollama…'}<br/>基础公式与表格编辑仍可使用。</span></div>}
          <button className={'unified-tab '+(mode==='assistant'?'selected':'')} disabled={thinking} onClick={()=>{setMode('assistant');setPending(null);setReply('');}}><Sparkles size={16}/> 统一 AI 对话</button><details className="professional-tools" open={mode!=='assistant'?true:undefined}><summary>专业工具</summary><div className="agent-modes"><button disabled={thinking} className={mode==='generate'?'selected':''} onClick={()=>{setMode('generate');setPending(null);setReply('');}}>生成 / 填充</button><button disabled={thinking} className={mode==='explain'?'selected':''} onClick={()=>{setMode('explain');setPending(null);setReply('');setPrompt('解释这个公式');}}>解释公式</button><button disabled={thinking} className={mode==='clean'?'selected':''} onClick={()=>{setMode('clean');setPending(null);setReply('');}}>数据清洗</button><button disabled={thinking} className={mode==='analysis'?'selected':''} onClick={()=>{setMode('analysis');setPending(null);setReply('');}}>数据分析</button></div><button className={'workflow-tab '+(mode==='workflow'?'selected':'')} disabled={thinking} onClick={()=>{setMode('workflow');setPending(null);setReply('');}}><Sparkles size={15}/> 多步骤 Agent</button><button className={'workflow-tab '+(mode==='research'?'selected':'')} disabled={thinking} onClick={()=>{setMode('research');setPending(null);setReply('');}}>科研统计</button><button className={'workflow-tab '+(mode==='regression'?'selected':'')} disabled={thinking} onClick={()=>{setMode('regression');setPending(null);setReply('');}}>回归分析</button><button className={'workflow-tab '+(mode==='evaluation'?'selected':'')} disabled={thinking} onClick={()=>{setMode('evaluation');setPending(null);setReply('');}}>模型评价 / 生存分析</button><button className={'workflow-tab '+(mode==='report'?'selected':'')} disabled={thinking} onClick={()=>{setMode('report');setPending(null);setReply('');}}>科研报告</button></details>
          {mode==='assistant'?<AssistantPanel key={epoch} getApi={()=>api.current} ready={ready&&!busy} workingChanged={setThinking} flash={flash} workbookName={name} onDemo={()=>load('regression-demo')}/>:mode==='clean'?<CleanPanel getApi={()=>api.current} ready={ready&&!busy} onDemo={()=>{void load('cleaning-demo');}} flash={flash}/>:mode==='analysis'?<AnalysisPanel getApi={()=>api.current} ready={ready&&!busy} flash={flash}/>:mode==='workflow'?<WorkflowPanel key="workflow" getApi={()=>api.current} ready={ready&&!busy} onDemo={()=>load('workflow-demo')} flash={flash} workbookName={name}/>:mode==='research'?<ResearchPanel getApi={()=>api.current} ready={ready&&!busy} onDemo={()=>load('research-demo')} flash={flash}/>:mode==='regression'?<RegressionPanel getApi={()=>api.current} ready={ready&&!busy} onDemo={()=>load('regression-demo')} flash={flash}/>:mode==='evaluation'?<EvaluationPanel getApi={()=>api.current} ready={ready&&!busy} onDemo={()=>load('regression-demo')} flash={flash}/>:mode==='report'?<WorkflowPanel key="report" reportMode getApi={()=>api.current} ready={ready&&!busy} onDemo={()=>load('regression-demo')} flash={flash} workbookName={name}/>:<>
          <label className="field-label" htmlFor="agent-target">{mode==='generate'?'目标区域':'公式单元格'}</label>
          <div className="target-row"><input id="agent-target" value={target} maxLength={40} placeholder="留空使用当前选区" disabled={thinking} onChange={e=>{setTarget(e.target.value);setPending(null);}}/><button disabled={!ready||thinking} title="使用当前选区" onClick={()=>{setTarget(api.current?.getActiveWorkbook()?.getActiveRange()?.getA1Notation()||'');setPending(null);}}>选区</button></div>
          <label className="context-option"><input type="checkbox" checked={includeHeaders} disabled={thinking} onChange={e=>{setIncludeHeaders(e.target.checked);setPending(null);}}/>提供第 1 行表头给本地模型</label>
          <div className="memory-row"><label className="context-option"><input type="checkbox" checked={remember} disabled={thinking} onChange={e=>{setRemember(e.target.checked);memory.current={key:'',turns:[]};setHistoryCount(0);}}/>连续公式指令</label><button disabled={thinking||!historyCount} onClick={()=>{memory.current={key:'',turns:[]};setHistoryCount(0);}}>清除上下文</button></div>
          {!pending&& !thinking&&<><p className="mini-label">指令示例 · {mode==='generate'?'先选择目标区域':'先选择已有公式'}</p>
          {(mode==='generate'?[['E2:E7','用销量乘以单价计算收入'],['E9','计算 E2:E7 的总收入'],['F2:F7','将 E 列收入乘以 1.05']]:[['E2','解释这个公式和引用'],['E9','解释这个汇总公式']]).map(([area,p])=><button className="example" disabled={thinking} key={p} onClick={()=>{setPrompt(p);setTarget(area);setPending(null);setReply('');}}><span>{p}</span><ArrowUpRight size={15}/></button>)}</>}
          {thinking&&<div className="reply" role="status"><LoaderCircle size={17} className="spin"/><span>正在生成公式… 复杂指令可能需要模型推理。</span></div>}
          {reply&&<div className="reply" role="status"><Sparkles size={16}/><span>{reply}</span></div>}
          {pending&&<div className="plan-card"><div className="plan-head"><strong>写入预览</strong><span>{pending.sheetName}!{pending.target}</span></div><p>{pending.data.formulas.flat().length} 个公式 · {pending.overwrite? '将覆盖 '+pending.overwrite+' 个非空单元格':'目标区域为空'}</p><div className="formula-list">{pending.data.formulas.map((row,i)=>row.map((f,j)=><div key={i+':'+j}><small>{columnLabel(pending.startColumn+j)}{pending.startRow+i+1}{pending.old[i]?.[j]?' · 原 '+pending.old[i][j]:''}</small><code>{f}</code></div>))}</div><div className="plan-actions"><button onClick={()=>{setPending(null);setReply('已取消，未修改表格。');}}>取消</button><button className="confirm-plan" onClick={applyPlan}>确认写入</button></div></div>}
        </>}
        </div>
        {mode!=='assistant'&&mode!=='clean'&&mode!=='analysis'&&mode!=='workflow'&&mode!=='research'&&mode!=='regression'&&mode!=='evaluation'&&mode!=='report'&&<div className="aside-bottom"><div className="compose"><textarea value={prompt} disabled={thinking} onChange={e=>{setPrompt(e.target.value);setPending(null);}} placeholder="描述要生成或解释的公式…" maxLength={2000}/><button disabled={!prompt.trim()||thinking||!ready} onClick={ask} title="发送"><Send size={17}/></button></div><p><Database size={13}/> 本地模型 · 不上传完整工作簿</p></div>}
      </aside>}
    </main>
    <footer><div role="status" className={error?'error':''}>{error?<AlertCircle size={14}/>:<CheckCircle2 size={14}/>}<span>{message}</span></div><div className="save-indicator"><span className={projects.failed?'save-failed':'save-ok'} title={projects.status}>{projects.status}</span>{projects.failed&&<button disabled={busy} onClick={saveCopy}>另存为新项目</button>}<span>Ctrl + S 本地保存</span></div></footer>
    {projectPanel&&<ProjectPanel active={projects.active?.id||null} onClose={()=>setProjectPanel(false)} onOpen={openProject} onSave={saveLocal}/>}
    {help&&<div className="modal-layer" onClick={()=>setHelp(false)}><section className="modal" onClick={e=>e.stopPropagation()}><h2>快速开始</h2><ol><li>打开 .xlsx、.csv、.tsv，或使用内置示例。</li><li>双击单元格编辑，支持公式、复制粘贴、撤销和 Sheet 标签切换。</li><li>AI 侧栏：在统一 AI 对话直接发任务，自动选择工具；核对目标、选区与预览后确认。专业工具仍可展开使用。</li><li>修改文件名，点击「导出 XLSX」保存新副本。</li></ol><p>原文件不会覆盖。已提交的编辑自动保存至本地项目，关闭前仍请确认保存状态。历史版本可恢复为独立副本。高级对象及复杂格式不保证无损往返。</p><button className="primary" onClick={()=>setHelp(false)}>知道了</button></section></div>}
  </div>;
}
createRoot(document.getElementById('root')!).render(<App/>);
