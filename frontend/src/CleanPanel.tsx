import {useState} from 'react';
import {Sparkles, LoaderCircle, ArrowUpRight, AlertCircle, Database, Send} from 'lucide-react';
import type {createUniver} from '@univerjs/presets';
import {resultSheet} from './resultSheet';
import {resolveDataRange,validateDataRange,selectedData} from './dataRange';
import type {ICellData} from '@univerjs/core';

type Api=ReturnType<typeof createUniver>['univerAPI'];
type Scalar=string|number|boolean|null;
type Result={status:'preview'|'report'|'clarify';message:string;action?:string;result_values?:Scalar[][];source:'rules'|'llm';selection?:string;changed?:number;matches?:number;changes?:{cell:string;before:Scalar;after:Scalar}[];hits?:{row:number;column?:string;value?:Scalar;values?:Scalar[]}[];notes?:string[];values?:Scalar[][];columns?:{column:string;header:string}[]};
type Preview={result:Result;id:string;sheetId:string;sheetName:string;target:string;before:string;old:Scalar[][]};
const presets=['检测缺失值','查找重复记录','删除重复记录','去除首尾空格','用 0 填充缺失值','用均值填充缺失值','统一为大写','统一为小写','转换为数字','统一日期格式','按 D 列升序排序','筛选 D 列 >= 10'];
const display=(x:Scalar|undefined)=>x===null||x===undefined||x===''?'（空）':String(x);
export function scalar(c:ICellData|null|void):Scalar{
  if(!c)return null;
  if(c.f||c.si||c.p) throw new Error('清洗选区含公式或富文本，请选择仅含普通数据的区域；避免破坏公式。');
  if(c.v===undefined||c.v===null)return null;
  if(c.t===3)return c.v===1||c.v===true||c.v==='1'||c.v==='TRUE';
  if(typeof c.v==='number'||typeof c.v==='string'||typeof c.v==='boolean')return c.v;
  throw new Error('选区包含不支持的单元格类型');
}
function toCell(v:Scalar):ICellData{
  if(v===null)return {v:null};
  if(typeof v==='boolean')return {v:v?1:0,t:3};
  if(typeof v==='number')return {v,t:2};
  return {v,t:4};
}
export default function CleanPanel({getApi,ready,onDemo,flash}:{getApi:()=>Api|null;ready:boolean;onDemo:()=>void;flash:(ms:string,err?:boolean)=>void}){
  const [target,setTarget]=useState(''),[header,setHeader]=useState(true),[instruction,setInstruction]=useState(''),[pending,setPending]=useState<Preview|null>(null);
  const [result,setResult]=useState<Result|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState('');
  const [sheetLink,setSheetLink]=useState<{workbook:string;source:string;result:string;name:string}|null>(null);
  const [filterCol,setFilterCol]=useState('D'),[filterOp,setFilterOp]=useState('>='),[filterValue,setFilterValue]=useState('10');
  const clear=()=>{setSheetLink(null);setPending(null);setResult(null);setError('');};
  async function run(command=instruction){
    if(busy||!ready||!command.trim())return;
    clear();setBusy(true);
    try{
      const wb=getApi()?.getActiveWorkbook();if(!wb)throw new Error('没有活动工作簿');
      const sh=wb.getActiveSheet();
      const requested=target.trim()||wb.getActiveRange()?.getA1Notation()||'';
      const range=resolveDataRange(sh,requested);validateDataRange(sh,range);setTarget(range.getA1Notation());
      const cells=range.getCellDatas(),old=cells.map(row=>row.map(scalar));
      const before=JSON.stringify(cells),selection=range.getA1Notation();
      const ids={id:wb.getId(),sheetId:sh.getSheetId(),sheetName:sh.getSheetName()};
      const response=await fetch('/api/clean/plan',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({instruction:command.trim(),selection,rows:Math.min(sh.getMaxRows(),20000),columns:Math.min(sh.getMaxColumns(),512),header,values:old})});
      const data=await response.json();
      if(!response.ok)throw new Error(typeof data.detail==='string'?data.detail:JSON.stringify(data.detail));
      const active=getApi()?.getActiveWorkbook();
      if(active?.getId()!==ids.id||active.getActiveSheet().getSheetId()!==ids.sheetId)throw new Error('工作簿或工作表已切换，请重新生成');
      const res=data as Result;setResult(res);
      if(res.action==='filter'){
        if(JSON.stringify(range.getCellDatas())!==before)throw new Error('筛选时原表数据已变化，请重新执行');
        const rows=res.result_values;
        if(!rows||rows.length!==((res.matches??0)+(header?1:0)))throw new Error('筛选结果格式无效');
        const output=resultSheet(active,'筛选结果',rows,range.getWidth(),header);
        setSheetLink({workbook:ids.id,source:ids.sheetId,result:output.getSheetId(),name:output.getSheetName()});
        flash('已生成 '+output.getSheetName()+'：'+res.matches+' 条记录，原表保留。');
      }
      if(res.status==='preview'){
        if(res.selection!==selection||res.values?.length!==old.length||res.values.some((row,i)=>row.length!==old[i].length||row.some(v=>v!==null&&!['string','number','boolean'].includes(typeof v))))throw new Error('返回范围无效');
        setPending({result:res,...ids,target:selection,before,old});
      }
    }catch(e){setError(String(e));}finally{setBusy(false);}
  }
  function apply(){
    if(!pending)return;
    try{
      const wb=getApi()?.getActiveWorkbook(),sh=wb?.getActiveSheet();
      if(!wb||!sh||wb.getId()!==pending.id||sh.getSheetId()!==pending.sheetId||sh.getSheetName()!==pending.sheetName)throw new Error('工作表已切换，请重新生成');
      const range=sh.getRange(pending.target);
      if(range.isPartOfMerge()||JSON.stringify(range.getCellDatas())!==pending.before)throw new Error('选区数据已变化，必须重新预览');
      const next=pending.result.values!;
      // One batch, values only. Keep original cell styles and existing header cells intact.
      // Univer's setValues supports sparse IObjectMatrixPrimitiveType with absolute worksheet indices.
      const patch:Record<number,Record<number,ICellData>>={};
      next.forEach((row,i)=>row.forEach((v,j)=>{if(v!==pending.old[i][j]){(patch[range.getRow()+i]??={})[range.getColumn()+j]=toCell(v);}}));
      range.setValues(patch);
      const actual=range.getCellDatas().map(row=>row.map(scalar));
      const equiv=(a:Scalar,b:Scalar)=>a===b||(a===null&&b==='')||(a===''&&b===null);
      if(actual.some((row,i)=>row.some((v,j)=>!equiv(v,next[i][j]))))throw new Error('未能确认全部修改，请核对或撤销');
      flash('清洗完成：'+pending.result.changed+' 格修改，可撤销。');setPending(null);
      setResult({status:'report',source:pending.result.source,message:'清洗完成：已修改 '+pending.result.changed+' 格，可使用撤销。'});
    }catch(e){setError(String(e));setPending(null);}
  }
  return <>
    <div className="clean-controls">
      <button className="clean-demo" disabled={busy} onClick={()=>{clear();setTarget('A1:E8');setHeader(true);onDemo();}}>打开清洗练习表 <ArrowUpRight size={14}/></button>
      <label className="field-label" htmlFor="clean-target">数据区域（选中完整记录列）</label>
      <div className="target-row"><input id="clean-target" value={target} placeholder="留空使用当前选区" disabled={busy} onChange={e=>{setTarget(e.target.value);clear();}}/><button disabled={busy||!ready} onClick={()=>{try{const wb=getApi()?.getActiveWorkbook();if(wb){setTarget(selectedData(wb));clear();}}catch(e){setError(String(e));}}}>选区</button><button disabled={busy||!ready} onClick={()=>{try{const wb=getApi()?.getActiveWorkbook();if(wb){setTarget(selectedData(wb,true));clear();}}catch(e){setError(String(e));}}}>整表</button></div>
      <label className="context-option"><input type="checkbox" checked={header} disabled={busy} onChange={e=>{setHeader(e.target.checked);clear();}}/>选区第 1 行是表头（保留）</label>
      <details className="filter-box" open><summary>条件筛选 · 生成结果表</summary>
        <div className="filter-fields"><input aria-label="筛选列" placeholder="列名或 D" value={filterCol} onChange={e=>setFilterCol(e.target.value)}/><select aria-label="筛选条件" value={filterOp} onChange={e=>setFilterOp(e.target.value)}>{['>=','>','<=','<','=','!=','包含'].map(v=><option key={v}>{v}</option>)}</select><input aria-label="筛选值" value={filterValue} onChange={e=>setFilterValue(e.target.value)}/></div>
        <button className="result-button" disabled={busy||!ready||!filterCol.trim()||!filterValue.trim()} onClick={()=>{const cmd='筛选 '+filterCol.trim()+' '+filterOp+' '+filterValue.trim();setInstruction(cmd);void run(cmd);}}>筛选并打开新 Sheet</button>
      </details>
      {!pending&&<><p className="mini-label">快速清洗指令</p><div className="clean-quick">{presets.map(p=><button disabled={busy} key={p} onClick={()=>{setInstruction(p);clear();}}>{p}</button>)}</div></>}
      <div className="compose clean-compose"><textarea aria-label="清洗指令" value={instruction} disabled={busy} onChange={e=>{setInstruction(e.target.value);clear();}} placeholder="例如：按 D 列升序排序" maxLength={2000}/><button title="执行清洗预览" disabled={!ready||busy||!instruction.trim()} onClick={()=>run()}>{busy?<LoaderCircle className="spin" size={17}/>:<Send size={17}/>}</button></div>
      <p className="clean-foot"><Database size={12}/> 常用操作无需模型；复杂指令仅发送列名和指令。</p>
      {busy&&<div className="reply"><LoaderCircle size={17} className="spin"/> 正在准备清洗预览…</div>}
      {error&&<div className="reply clean-error" role="alert"><AlertCircle size={16}/><span>{error}</span></div>}
      {result&&<div className="plan-card clean-result"><div className="plan-head"><strong>{pending?'清洗预览':'清洗结果'}</strong><span>{result.selection||''}</span></div><p>{result.message}</p><span className="clean-source">{result.source==='rules'?'快速规则 · 无需模型':'LLM 规划 · 本地执行'}</span>
        {result.notes?.map((n,i)=><p className="clean-note" key={i}>{n}</p>)}
        {(result.changes?.length??0)>0&&<div className="formula-list clean-changes">{result.changes!.map((c,i)=><div key={i}><small>{c.cell}</small><code>{display(c.before)} → {display(c.after)}</code></div>)}</div>}
        {sheetLink&&<><p className="sheet-success">已生成「{sheetLink.name}」，可直接在表格中编辑、复制和导出。</p><div className="plan-actions">{[[sheetLink.source,'返回原表'],[sheetLink.result,'查看结果表']].map(([id,label])=><button key={id} onClick={()=>{const wb=getApi()?.getActiveWorkbook();if(wb?.getId()===sheetLink.workbook&&wb.getSheetBySheetId(id)){wb.setActiveSheet(id);}else setError('工作表已不存在');}}>{label}</button>)}</div></>}
        {!sheetLink&&(result.hits?.length??0)>0&&<div className="formula-list clean-changes">{result.hits!.map((h,i)=><div key={i}><small>{h.column?h.column+h.row:'第 '+h.row+' 行'}</small><code>{h.values?h.values.map(display).join(' ｜ '):display(h.value)}</code></div>)}</div>}
        {!sheetLink&&((result.changed??0)>200||(result.matches??0)>200)&&<p>明细仅展示前 200 项，全部统计如上。</p>}
        {pending&&<div className="plan-actions"><button onClick={()=>{setPending(null);setResult({status:'report',source:result.source,message:'已取消，未修改表格。'});}}>取消</button><button className="confirm-plan" onClick={apply}>确认清洗</button></div>}
      </div>}
    </div>
  </>;
}
