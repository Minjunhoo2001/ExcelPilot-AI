import {useEffect,useState} from 'react';
import {resultSheet,type Api,type Scalar} from './resultSheet';
import {resolveDataRange,validateDataRange,selectedData} from './dataRange';
export type Chart={kind:'scatter'|'bar';title:string;points:[string|number,number][]};
type Result={message:string;table:Scalar[][];chart:Chart|null};
type ColumnOption={letter:string;label:string;numeric:number;records:number};
const validAddress=/^\$?[A-Z]{1,3}\$?[1-9]\d{0,5}(:\$?[A-Z]{1,3}\$?[1-9]\d{0,5})?$/;
function letter(n:number){let s='';for(n++;n>0;n=Math.floor((n-1)/26))s=String.fromCharCode(65+(n-1)%26)+s;return s;}
function numeric(v:unknown){return typeof v==='number'?Number.isFinite(v):typeof v==='string'&&/^-?(?:0|[1-9]\d*)(?:\.\d+)?$/.test(v.trim())&&Number.isFinite(Number(v));}
export function Plot({chart}:{chart:Chart}){
  const p=chart.points;if(!p.length)return null;
  const W=280,H=180,L=38,R=12,T=12,B=38;
  const y=p.map(v=>v[1]),min=Math.min(0,...y),max=Math.max(0,...y),sy=(v:number)=>T+(max-v)/(max-min||1)*(H-T-B);
  const x=p.map(v=>Number(v[0])),xmin=Math.min(...x),xmax=Math.max(...x),sx=(v:number)=>L+(v-xmin)/(xmax-xmin||1)*(W-L-R);
  const step=(W-L-R)/p.length;
  return <div className="analysis-plot"><strong>{chart.title}</strong><svg role="img" aria-label={chart.title} viewBox={`0 0 ${W} ${H}`}><line x1={L} x2={W-R} y1={sy(0)} y2={sy(0)} stroke="#9aaba5"/><line x1={L} x2={L} y1={T} y2={H-B} stroke="#9aaba5"/>{[min,max].map((n,i)=><text key={i} x={L-4} y={sy(n)+4} textAnchor="end" fontSize="9" fill="#627a70">{Number(n.toPrecision(3))}</text>)}
  {chart.kind==='scatter'?p.map(([a,b],i)=><circle key={i} cx={sx(Number(a))} cy={sy(b)} r={3} fill="#227d69" opacity=".65"><title>{a}, {b}</title></circle>):p.map(([a,b],i)=><g key={i}><rect x={L+i*step+step*.12} y={Math.min(sy(b),sy(0))} width={step*.76} height={Math.max(1,Math.abs(sy(b)-sy(0)))} fill="#267e69" rx="2"><title>{a}: {b}</title></rect>{p.length<=8&&<text x={L+(i+.5)*step} y={H-B+13} textAnchor="middle" fontSize="8" fill="#46675b">{String(a).slice(0,8)}</text>}</g>)}
  {chart.kind==='scatter'&&<><text x={L} y={H-B+15} fontSize="9">{Number(xmin.toPrecision(3))}</text><text x={W-R} y={H-B+15} textAnchor="end" fontSize="9">{Number(xmax.toPrecision(3))}</text></>}</svg></div>
}
export default function AnalysisPanel({getApi,ready,flash}:{getApi:()=>Api|null;ready:boolean;flash:(s:string,err?:boolean)=>void}){
  const [target,setTarget]=useState(''),[header,setHeader]=useState(true),[action,setAction]=useState('describe'),[x,setX]=useState(''),[y,setY]=useState(''),[busy,setBusy]=useState(false),[result,setResult]=useState<Result|null>(null),[error,setError]=useState(''),[link,setLink]=useState<{wb:string;source:string;id:string;name:string}|null>(null);
  const [options,setOptions]=useState<ColumnOption[]>([]),[source,setSource]=useState<{wb:string;sheet:string;name:string}|null>(null);
  function scan(address=target){
    setOptions([]);setSource(null);
    const wb=getApi()?.getActiveWorkbook();if(!wb)return [];
    const sh=wb.getActiveSheet(),area=(address.trim()||wb.getActiveRange()?.getA1Notation()||'').toUpperCase();
    try{
      const range=resolveDataRange(sh,area);validateDataRange(sh,range);
      const values=range.getValues(),records=values.slice(header?1:0).filter(row=>row.some(v=>v!==null&&v!==undefined&&String(v).trim()!==''));
      const cols=Array.from({length:range.getWidth()},(_,j)=>{
        const col=letter(range.getColumn()+j);
        return {letter:col,label:header?String(values[0]?.[j]??'').trim()||col:col,numeric:records.filter(row=>numeric(row[j])).length,records:records.length};
      });
      setOptions(cols);setSource({wb:wb.getId(),sheet:sh.getSheetId(),name:sh.getSheetName()});return cols;
    }catch{return [];}
  }
  useEffect(()=>{if(ready)scan();},[target,header]);
  function capture(set:(v:string)=>void){
    setError('');
    const wb=getApi()?.getActiveWorkbook(),area=wb?.getActiveRange();
    if(!wb||!area){setError('请先在表格中拖动选择一列数据');return;}
    if(!target.trim()){setError('请先设置完整数据区域，再选择 X 或 Y');return;}
    if(source&&(source.wb!==wb.getId()||source.sheet!==wb.getActiveSheet().getSheetId())){setError('请返回源工作表，或重新识别当前表的数据区域');return;}
    if(area.getWidth()!==1){setError('X 或 Y 必须选择单列区域');return;}
    set(area.getA1Notation());
  }
  function autoPick(){
    const area=target.trim()||getApi()?.getActiveWorkbook()?.getActiveRange()?.getA1Notation()||'';
    setTarget(area);const cols=scan(area).filter(c=>c.numeric>0);
    if(!cols.length){setError('未识别到数值列，请检查数据区域');return;}
    if(!['describe','histogram'].includes(action)&&action!=='group'&&cols.length<2){setError('至少需要两列数值变量');return;}
    setError('');
    setX(cols[0].letter);if(!['describe','histogram'].includes(action)&&cols.length>1)setY(cols[1].letter);
  }
  function variable(which:'X'|'Y',value:string,set:(v:string)=>void){
    return <><div className="target-row"><input aria-label={'分析 '+which+' 列'} value={value} placeholder="D / 单价 / D2:D7" onChange={e=>set(e.target.value)} disabled={busy}/><button title={'从表格选取 '+which+' 区域'} aria-label={'选取 '+which+' 区域'} onClick={()=>capture(set)} disabled={busy||!ready}>选区</button></div>
      <select className="variable-select" aria-label={'选择 '+which+' 表头'} value="" onChange={e=>{if(e.target.value)set(e.target.value);}} disabled={busy||!options.length}><option value="">从表头选择…</option>{options.map(c=><option key={c.letter} value={c.letter}>{c.letter} · {c.label}{c.numeric?('（'+c.numeric+'/'+c.records+' 数值）'):'（非数值）'}</option>)}</select></>;
  }
  async function run(){
    setBusy(true);setError('');setResult(null);setLink(null);
    try{
      const wb=getApi()?.getActiveWorkbook();if(!wb)throw new Error('没有活动工作簿');
      const sh=wb.getActiveSheet();
      if(source&&(source.wb!==wb.getId()||source.sheet!==sh.getSheetId()))throw new Error('当前工作表已切换，请返回源表或点击“识别列”重新绑定数据区域');
      const selection=(target.trim()||wb.getActiveRange()?.getA1Notation()||'A1').toUpperCase();
      const range=resolveDataRange(sh,selection);validateDataRange(sh,range);
      const values=range.getValues();const before=JSON.stringify(values);
      const response=await fetch('/api/analysis/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({selection:range.getA1Notation(),rows:Math.min(sh.getMaxRows(),20000),columns:Math.min(sh.getMaxColumns(),512),header,action,x,y,values})});
      const data=await response.json();if(!response.ok)throw new Error(typeof data.detail==='string'?data.detail:JSON.stringify(data.detail));
      const active=getApi()?.getActiveWorkbook();if(active?.getId()!==wb.getId()||active.getActiveSheet().getSheetId()!==sh.getSheetId()||JSON.stringify(range.getValues())!==before)throw new Error('源表或数据已变化，请重新分析');
      const res=data as Result;
      const output=resultSheet(active,'分析结果',res.table,res.table[0].length,true);
      setResult(res);setLink({wb:wb.getId(),source:sh.getSheetId(),id:output.getSheetId(),name:output.getSheetName()});flash('已生成 '+output.getSheetName());
    }catch(e){setError(e instanceof Error?e.message:String(e));}finally{setBusy(false);}
  }
  return <div className="clean-controls analysis-controls">
    <label className="field-label">数据区域</label><div className="target-row"><input aria-label="分析选区" value={target} onChange={e=>setTarget(e.target.value)} placeholder="例如 A1:E7" disabled={busy}/><button disabled={busy||!ready} onClick={()=>{try{const wb=getApi()?.getActiveWorkbook();if(wb){const a=selectedData(wb);setTarget(a);scan(a);}}catch(e){setError(String(e));}}}>选区</button><button disabled={busy||!ready} onClick={()=>{try{const wb=getApi()?.getActiveWorkbook();if(wb){const a=selectedData(wb,true);setTarget(a);scan(a);}}catch(e){setError(String(e));}}}>整表</button></div>
    <label className="context-option"><input type="checkbox" checked={header} disabled={busy} onChange={e=>setHeader(e.target.checked)}/>第一行为表头</label>
    <div className="analysis-source"><span>{source?source.name+' · '+options.length+' 列（'+options.filter(c=>c.numeric>0).length+' 含数值）':'请选择完整数据区域'}</span><button disabled={!ready||busy} onClick={()=>{const a=target.trim()||getApi()?.getActiveWorkbook()?.getActiveRange()?.getA1Notation()||'';setTarget(a);scan(a);}}>识别列</button></div>
    <label className="field-label">分析方法</label><select aria-label="分析方法" value={action} disabled={busy} onChange={e=>{setAction(e.target.value);setX('');setY('');}}>{[['describe','描述性统计'],['group','分组汇总'],['pearson','Pearson 相关'],['spearman','Spearman 相关'],['histogram','直方图'],['scatter','散点图']].map(([v,t])=><option value={v} key={v}>{t}</option>)}</select>
    <label className="field-label">{action==='group'?'分组列':action==='describe'?'数值列（留空分析全部列）':'X 列 / 数值列'}</label>{variable('X',x,setX)}
    {!['describe','histogram'].includes(action)&&<><label className="field-label">Y 数值列</label>{variable('Y',y,setY)}</>}
    <div className="analysis-hint">可输入列字母、表头或单列范围；拖动选中数据后点对应的「选区」。X/Y 必须对应同一行。</div>
    {action!=='group'&&<button className="analysis-auto" onClick={autoPick} disabled={!ready||busy}>自动选择数值列</button>}
    <button className="result-button" disabled={!ready||busy||(action!=='describe'&&!x.trim())||(!['describe','histogram'].includes(action)&&!y.trim())} onClick={run}>{busy?'分析中…':'开始分析 · 生成 Sheet'}</button>
    <p className="clean-foot">本地统计引擎 · 无需模型 · 原始数据不变</p>
    {error&&<div role="alert" className="reply clean-error">{error}</div>}
    {result&&<div className="plan-card"><strong>分析结果</strong><p>{result.message}</p>{link&&<><p className="sheet-success">已生成「{link.name}」</p><div className="plan-actions">{[[link.source,'返回原表'],[link.id,'查看结果表']].map(([id,label])=><button key={id} onClick={()=>{const wb=getApi()?.getActiveWorkbook();if(wb?.getId()===link.wb&&wb.getSheetBySheetId(id))wb.setActiveSheet(id);else setError('工作表已不存在');}}>{label}</button>)}</div></>}{result.chart&&<Plot chart={result.chart}/>}</div>}
  </div>
}
