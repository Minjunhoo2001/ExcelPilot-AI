import {useState,useRef} from 'react';
import {type Api,type Scalar,resultSheet} from './resultSheet';
import {resolveDataRange,validateDataRange,selectedData} from './dataRange';
export type ForestChart={kind:'forest';title:string;scale:'β'|'OR'|'HR';points:{label:string;estimate:number;low:number;high:number;p:number}[]};
type Result={table:Scalar[][];message:string;chart:ForestChart;warnings:string[]};
type Col={id:string;name:string;levels:Scalar[];many:boolean};
type Predictor={column:string;kind:'continuous'|'categorical';reference:Scalar};
const letter=(n:number)=>{let s='';for(n++;n>0;n=Math.floor((n-1)/26))s=String.fromCharCode(65+(n-1)%26)+s;return s;};
const fmt=(v:number)=>Number(v.toPrecision(4)).toString();
const label=(v:Scalar)=>typeof v==='string'?v+' · 文本':String(v)+' · '+(typeof v==='boolean'?'布尔':'数值');
export function ForestPlot({chart}:{chart:ForestChart}){
 const points=chart.points,log=chart.scale!=='β',transform=(v:number)=>log?Math.log(v):v,base=log?0:0;
 if(!points.length)return null;
 const vals=points.flatMap(p=>[transform(p.low),transform(p.high),base]),lo=Math.min(...vals),hi=Math.max(...vals),span=hi-lo||1;
 const L=102,R=266,H=34+points.length*30,s=(v:number)=>L+(v-lo)/span*(R-L),tick=log?1:0;
 return <div className="analysis-plot"><strong>{chart.title}</strong><svg role="img" aria-label="回归森林图" viewBox={`0 0 280 ${H}`}><line x1={s(base)} x2={s(base)} y1={8} y2={H-24} stroke="#849a90" strokeDasharray="4 3"/>{points.map((p,i)=>{const y=14+i*30;return <g key={i}><text x="2" y={y+3} fontSize="9">{p.label.slice(0,17)}<title>{p.label}</title></text><line x1={s(transform(p.low))} x2={s(transform(p.high))} y1={y} y2={y} stroke="#286854" strokeWidth="1.5"/><circle cx={s(transform(p.estimate))} cy={y} r="3.5" fill="#1d6a55"/><text x={L} y={y+12} fontSize="8" fill="#526a61">{fmt(p.estimate)} [{fmt(p.low)}, {fmt(p.high)}]</text><title>{p.label}: {fmt(p.estimate)} [{fmt(p.low)}, {fmt(p.high)}]</title></g>})}<line x1={L} y1={H-17} x2={R} y2={H-17} stroke="#849a90"/><text x={L} y={H-4} fontSize="9">{fmt(log?Math.exp(lo):lo)}</text><text x={R} y={H-4} textAnchor="end" fontSize="9">{fmt(log?Math.exp(hi):hi)}</text><text x={s(base)} y={H-4} textAnchor="middle" fontSize="8">{tick}</text></svg><small>{log?'对数效应轴 · 无效线=1':'系数轴 · 无效线=0'}</small></div>
}
export default function RegressionPanel({getApi,ready,flash,onDemo}:{getApi:()=>Api|null;ready:boolean;flash:(msg:string,err?:boolean)=>void;onDemo:()=>Promise<boolean>}){
 const [area,setArea]=useState(''),[header,setHeader]=useState(true),[cols,setCols]=useState<Col[]>([]),[bound,setBound]=useState<{wb:string;sheet:string;area:string}|null>(null);
 const [model,setModel]=useState<'linear'|'logistic'|'cox'>('logistic'),[mode,setMode]=useState<'adjusted'|'univariate'>('adjusted'),[outcome,setOutcome]=useState(''),[time,setTime]=useState(''),[event,setEvent]=useState<Scalar>(null),[preds,setPreds]=useState<Predictor[]>([]);
 const [busy,setBusy]=useState(false),[error,setError]=useState(''),[result,setResult]=useState<Result|null>(null),[link,setLink]=useState<{wb:string;src:string;out:string;name:string}|null>(null);const lock=useRef(false);
 function clearResult(){setError('');setResult(null);setLink(null)}
 function scan(a:string,head=header){
  clearResult();setBound(null);setCols([]);setPreds([]);setOutcome('');setTime('');setEvent(null);
  try{const wb=getApi()?.getActiveWorkbook();if(!wb)throw new Error('没有活动工作簿');const sh=wb.getActiveSheet(),range=resolveDataRange(sh,a);validateDataRange(sh,range);const vals=range.getValues(),width=range.getWidth();const columns:Col[]=[];
   for(let j=0;j<width;j++){const distinct=new Map<string,Scalar>();let many=false;for(let i=head?1:0;i<vals.length;i++){const v=vals[i][j] as Scalar;if(v===null||v===undefined||typeof v==='string'&&!v.trim())continue;distinct.set(JSON.stringify(v),v);if(distinct.size>20){many=true;break;}}
    const id=letter(range.getColumn()+j);columns.push({id,name:head?String(vals[0][j]??'').trim()||id:id,levels:[...distinct.values()],many});}
   const actual=range.getA1Notation();setArea(actual);setCols(columns);setBound({wb:wb.getId(),sheet:sh.getSheetId(),area:actual});return true;
  }catch(e){setError(String(e));return false;}
 }
 function chooseArea(whole:boolean){try{const wb=getApi()?.getActiveWorkbook();if(wb)scan(selectedData(wb,whole));}catch(e){setError(String(e));}}
 function field(name:string,value:string,set:(v:string)=>void,exclude:string[]=[]){return <><label className="field-label">{name}</label><select aria-label={name} disabled={busy} value={value} onChange={e=>{clearResult();set(e.target.value);}}><option value="">请选择列</option>{cols.filter(c=>!exclude.includes(c.id)).map(c=><option key={c.id} value={c.id}>{c.id} · {c.name}</option>)}</select></>}
 function levels(name:string,col:string,value:Scalar,set:(v:Scalar)=>void){const c=cols.find(c=>c.id===col);return <><label className="field-label">{name}</label><select aria-label={name} disabled={busy||!c||c.many} value={value===null?'':JSON.stringify(value)} onChange={e=>{clearResult();set(e.target.value?JSON.parse(e.target.value):null)}}><option value="">{c?.many?'水平太多，请检查变量':'请选择具体水平'}</option>{c&&!c.many&&c.levels.map(v=><option key={JSON.stringify(v)} value={JSON.stringify(v)}>{label(v)}</option>)}</select></>}
 function replacePred(column:string,kind:Predictor['kind']|null){clearResult();setPreds(p=>[...p.filter(v=>v.column!==column),...(kind?[{column,kind,reference:null}]:[])]);}
 function chooseOutcome(v:string){setOutcome(v);setEvent(null);setPreds(p=>p.filter(x=>x.column!==v));if(time===v)setTime('')}
 function chooseTime(v:string){setTime(v);setPreds(p=>p.filter(x=>x.column!==v));}
 async function run(){
  if(lock.current||!ready)return;lock.current=true;setBusy(true);clearResult();
  try{const wb=getApi()?.getActiveWorkbook();if(!wb)throw new Error('没有活动工作簿');const sh=wb.getActiveSheet();if(!bound||bound.wb!==wb.getId()||bound.sheet!==sh.getSheetId()||bound.area!==area)throw new Error('请为当前工作表重新识别区域');
   if(wb.getSheets().length>=50)throw new Error('最多 50 个 Sheet');const range=resolveDataRange(sh,area);validateDataRange(sh,range);const values=range.getValues(),before=JSON.stringify(values);
   const res=await fetch('/api/regression/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({selection:range.getA1Notation(),rows:Math.min(sh.getMaxRows(),20000),columns:Math.min(sh.getMaxColumns(),512),header,values,model,mode,outcome,event:model==='linear'?null:event,time:model==='cox'?time:'',predictors:preds})});const data=await res.json();if(!res.ok)throw new Error(typeof data.detail==='string'?data.detail:JSON.stringify(data.detail));
   const active=getApi()?.getActiveWorkbook();if(active?.getId()!==wb.getId()||active.getActiveSheet().getSheetId()!==sh.getSheetId()||JSON.stringify(range.getValues())!==before)throw new Error('源表或数据已变化，请重新分析');
   const output=resultSheet(active,model==='linear'?'线性回归':model==='logistic'?'Logistic 回归':'Cox 回归',data.table,data.table[0].length,true);setResult(data);setLink({wb:wb.getId(),src:sh.getSheetId(),out:output.getSheetId(),name:output.getSheetName()});flash('已生成 '+output.getSheetName());
  }catch(e){setError(e instanceof Error?e.message:String(e));}finally{lock.current=false;setBusy(false);}
 }
 function go(id:string){const w=getApi()?.getActiveWorkbook();if(w&&link&&w.getId()===link.wb&&w.getSheetBySheetId(id))w.setActiveSheet(id);else setError('工作表已不存在')}
 const valid=!!bound&&!!outcome&&(model==='linear'||event!==null)&&(model!=='cox'||!!time)&&preds.length>0&&preds.every(p=>p.kind==='continuous'||p.reference!==null)
 return <div className="clean-controls analysis-controls research-controls regression-controls">
 <button className="clean-demo" disabled={!ready||busy} onClick={async()=>{if(await onDemo()){setHeader(true);if(scan('A1:H241',true)){setModel('logistic');setMode('adjusted');setOutcome('B');setEvent('case');setPreds([{column:'E',kind:'continuous',reference:null},{column:'C',kind:'continuous',reference:null},{column:'D',kind:'categorical',reference:'F'}]);}}}}>打开回归模拟队列 ↗</button>
 <label className="field-label">分析区域</label><div className="target-row"><input aria-label="回归区域" value={area} placeholder="留空使用整表" disabled={busy} onChange={e=>{setArea(e.target.value);setBound(null);clearResult()}}/><button disabled={!ready||busy} onClick={()=>chooseArea(false)}>选区</button><button disabled={!ready||busy} onClick={()=>chooseArea(true)}>整表</button></div>
 <button className="analysis-auto" disabled={!ready||busy} onClick={()=>scan(area)}>识别区域变量</button><label className="context-option"><input type="checkbox" checked={header} disabled={busy} onChange={e=>{setHeader(e.target.checked);if(bound)scan(area,e.target.checked);}}/>第一行为表头</label>
 <label className="field-label">回归模型</label><select aria-label="回归模型" value={model} disabled={busy} onChange={e=>{setModel(e.target.value as typeof model);setOutcome('');setEvent(null);setTime('');clearResult()}}><option value="linear">线性回归 · β</option><option value="logistic">Logistic 回归 · OR</option><option value="cox">Cox 回归 · HR</option></select>
 <label className="field-label">分析模式</label><select aria-label="分析模式" value={mode} disabled={busy} onChange={e=>{setMode(e.target.value as typeof mode);clearResult()}}><option value="adjusted">同一模型（多因素调整）</option><option value="univariate">批量单因素（分别拟合）</option></select>
 {field(model==='linear'?'连续结局 Y':model==='cox'?'事件状态列':'二分类结局 Y',outcome,chooseOutcome,[time])}
 {model!=='linear'&&levels('事件值（编码为 1）',outcome,event,setEvent)}
 {model==='cox'&&field('随访时间列',time,chooseTime,[outcome])}
 <div className="research-vars"><div className="research-var-head"><span>预测变量 / 协变量</span><span>连续</span><span>分类</span></div>{cols.filter(c=>c.id!==outcome&&c.id!==time).map(c=>{const p=preds.find(v=>v.column===c.id);return <div key={c.id}><div className="research-var-row"><span title={c.name}>{c.id} · {c.name}</span><input type="checkbox" aria-label={'回归连续 '+c.id} checked={p?.kind==='continuous'} disabled={busy} onChange={()=>replacePred(c.id,p?.kind==='continuous'?null:'continuous')}/><input type="checkbox" aria-label={'回归分类 '+c.id} checked={p?.kind==='categorical'} disabled={busy||c.many} onChange={()=>replacePred(c.id,p?.kind==='categorical'?null:'categorical')}/></div>{p?.kind==='categorical'&&<div className="regression-reference">{levels(c.name+' 参考组',c.id,p.reference,v=>setPreds(all=>all.map(x=>x.column===c.id?{...x,reference:v}:x)))}</div>}</div>})}</div>
 <button className="result-button" disabled={!ready||busy||!valid} onClick={run}>{busy?'本地拟合中…':'执行回归 · 生成 Sheet'}</button><p className="clean-foot">完整案例分析 · 显式事件及参考组 · 95% CI · 原表保留</p>
 {error&&<div role="alert" className="reply clean-error">{error}</div>}
 {result&&<div className="plan-card"><strong>回归结果</strong><p>{result.message}</p>{link&&<><p className="sheet-success">已生成「{link.name}」</p><div className="plan-actions"><button onClick={()=>go(link.src)}>返回原表</button><button onClick={()=>go(link.out)}>查看结果表</button></div></>}{result.warnings.map((v,i)=><p className="clean-note" key={i}>{v}</p>)}<ForestPlot chart={result.chart}/><p className="clean-foot">完整估计与诊断见结果 Sheet；森林图只展示非截距参数，最多 60 项。</p></div>}
 </div>
}
