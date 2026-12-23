import {useState,useRef} from 'react';
import {type Api,type Scalar,resultSheet} from './resultSheet';
import {resolveDataRange,validateDataRange,selectedData} from './dataRange';
export type ROCChart={kind:'roc';title:string;auc:number;lower:number|null;upper:number|null;points:[number,number][];cutoff:number|null;operating:[number,number];n:number;metrics:{tp:number;fp:number;tn:number;fn:number;sensitivity:number;specificity:number;accuracy:number;balanced:number;ppv:number|null;npv:number|null;f1:number}};
type KMPoint=[number,number,number,number,number];
type KMCurve={label:string;n:number;events:number;median:number|null;points:KMPoint[];censors:[number,number,number][];risk:number[]};
export type KMChart={kind:'km';title:string;curves:KMCurve[];ticks:number[];maxTime:number;p:number|null;chi2:number|null;df:number|null;n:number};
export type EvaluationChart=ROCChart|KMChart;
type Result={table:Scalar[][];message:string;chart:EvaluationChart;warnings:string[]};
type Col={id:string;name:string;levels:Scalar[];many:boolean};
const letter=(n:number)=>{let s='';for(n++;n>0;n=Math.floor((n-1)/26))s=String.fromCharCode(65+(n-1)%26)+s;return s;};
const fmt=(v:number|null,d=4)=>v===null?'—':Number(v.toPrecision(d)).toString();
const pfmt=(v:number|null)=>v===null?'—':v<.001?'<0.001':v.toFixed(3);
const colors=['#1d7460','#3275b7','#b35e32','#9556a6','#8a782a','#bb4565','#447c89','#72513e','#3e7e37','#62539e'];
const compact=(v:string,n=22)=>v.length>n?v.slice(0,n-1)+'…':v;
function download(svg:SVGSVGElement|null,name:string){
 if(!svg)return;
 const clone=svg.cloneNode(true) as SVGSVGElement;clone.setAttribute('xmlns','http://www.w3.org/2000/svg');clone.removeAttribute('style');
 const url=URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(clone)],{type:'image/svg+xml;charset=utf-8'}));
 const a=document.createElement('a');a.href=url;a.download=name+'.svg';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function stepped(points:KMPoint[],idx:1|2|3,x:(v:number)=>number,y:(v:number)=>number){
 if(!points.length)return '';
 return `M ${x(points[0][0])} ${y(points[0][idx])} `+points.slice(1).map(p=>`H ${x(p[0])} V ${y(p[idx])}`).join(' ');
}
function band(points:KMPoint[],x:(v:number)=>number,y:(v:number)=>number){
 const n=points.length;let path=stepped(points,3,x,y);
 if(!n)return '';
 path+=` L ${x(points[n-1][0])} ${y(points[n-1][2])}`;
 for(let i=n-1;i>0;i--)path+=` V ${y(points[i-1][2])} H ${x(points[i-1][0])}`;
 return path+' Z';
}
export function EvaluationPlot({chart}:{chart:EvaluationChart}){
 const svg=useRef<SVGSVGElement>(null),[ci,setCi]=useState(true);
 const W=640,L=70,R=601,T=63,B=382,xt=(v:number)=>L+v*(R-L),yt=(v:number)=>B-v*(B-T);
 if(chart.kind==='roc'){
  const m=chart.metrics,H=443,ciText=chart.lower===null?'CI 不可估计':`95% CI ${fmt(chart.lower)}–${fmt(chart.upper)}`;
  return <div className="evaluation-plot">
   <svg ref={svg} xmlns="http://www.w3.org/2000/svg" role="img" aria-label="ROC 曲线" width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{width:'100%',height:'auto'}}>
    <rect width={W} height={H} fill="white"/><g fontFamily="Arial, sans-serif" fill="#163c34"><text x={L} y={27} fontSize="24" fontWeight="bold">ROC curve</text><text x={L} y={48} fontSize="14">AUC {fmt(chart.auc)} · {ciText} · N={chart.n}</text>
    {[0,.2,.4,.6,.8,1].map(v=><g key={v}><line x1={L} x2={R} y1={yt(v)} y2={yt(v)} stroke="#e5ece9"/><line x1={xt(v)} x2={xt(v)} y1={T} y2={B} stroke="#e5ece9"/><text x={L-9} y={yt(v)+5} fontSize="13" textAnchor="end">{v.toFixed(1)}</text><text x={xt(v)} y={B+20} fontSize="13" textAnchor="middle">{v.toFixed(1)}</text></g>)}
    <path d={`M ${L} ${T} V ${B} H ${R}`} stroke="#617b70" fill="none"/><line x1={L} y1={B} x2={R} y2={T} stroke="#a4b5ae" strokeDasharray="6 5"/>
    <polyline points={chart.points.map(p=>xt(p[0])+','+yt(p[1])).join(' ')} fill="none" stroke={colors[0]} strokeWidth="3.2" strokeLinejoin="round"/>
    <circle cx={xt(chart.operating[0])} cy={yt(chart.operating[1])} r="6" fill="#e69c49" stroke="#794b21"><title>所选阈值 {chart.cutoff===null?'全部预测阴性':chart.cutoff}</title></circle>
    <text x={L+(R-L)/2} y={H-12} fontSize="15" textAnchor="middle">False positive rate (1 − specificity)</text><text x="20" y={(B+T)/2} transform={`rotate(-90 20 ${(B+T)/2})`} fontSize="15" textAnchor="middle">Sensitivity</text></g>
   </svg>
   <div className="eval-metrics">{[['Sensitivity',m.sensitivity],['Specificity',m.specificity],['Accuracy',m.accuracy],['Balanced acc.',m.balanced],['PPV',m.ppv],['NPV',m.npv],['F1',m.f1]].map(([name,value])=><div key={String(name)}><small>{name}</small><b>{value===null?'—':(Number(value)*100).toFixed(1)+'%'}</b></div>)}</div>
   <p className="field-label">混淆矩阵 · 阈值 {chart.cutoff===null?'全部预测阴性':fmt(chart.cutoff,7)}</p><table className="eval-confusion"><thead><tr><th>实际 \ 预测</th><th>阳性</th><th>阴性</th></tr></thead><tbody><tr><th>阳性</th><td className="good">TP {m.tp}</td><td>FN {m.fn}</td></tr><tr><th>阴性</th><td>FP {m.fp}</td><td className="good">TN {m.tn}</td></tr></tbody></table>
   <button className="analysis-auto" onClick={()=>download(svg.current,'ROC-curve')}>下载 ROC 矢量图 SVG</button>
  </div>
 }
 const x=(v:number)=>xt(v/chart.maxTime),baseY=438,riskY=baseY+22+chart.curves.length*23,H=riskY+51+chart.curves.length*23;
 return <div className="evaluation-plot">
  <label className="context-option"><input type="checkbox" checked={ci} onChange={e=>setCi(e.target.checked)}/>显示 95% 置信区间</label>
  <svg ref={svg} xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Kaplan–Meier 生存曲线" width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{width:'100%',height:'auto'}}>
   <rect width={W} height={H} fill="white"/><g fontFamily="Arial, sans-serif" fill="#163c34"><text x={L} y="27" fontSize="24" fontWeight="bold">Kaplan–Meier survival</text><text x={L} y="48" fontSize="14">Log-rank P {chart.p===null?'= —':chart.p<.001?'<0.001':'= '+pfmt(chart.p)} · N={chart.n}</text>
   {[0,.2,.4,.6,.8,1].map(v=><g key={v}><line x1={L} y1={yt(v)} x2={R} y2={yt(v)} stroke="#e5ece9"/><text x={L-9} y={yt(v)+5} textAnchor="end" fontSize="13">{v.toFixed(1)}</text></g>)}
   {chart.ticks.map((v,i)=><g key={i}><line x1={x(v)} x2={x(v)} y1={T} y2={B} stroke="#e5ece9"/><text x={x(v)} y={B+20} textAnchor="middle" fontSize="13">{fmt(v)}</text></g>)}
   <path d={`M ${L} ${T} V ${B} H ${R}`} stroke="#617b70" fill="none"/>
   {ci&&chart.curves.map((c,i)=><path key={i} d={band(c.points,x,yt)} fill={colors[i]} fillOpacity=".13"/>)}
   {chart.curves.map((c,i)=><g key={i}><path d={stepped(c.points,1,x,yt)} fill="none" stroke={colors[i]} strokeWidth="3"/>{c.censors.filter((_,j)=>j%Math.max(1,Math.ceil(c.censors.length/300))===0).map((p,j)=><path key={j} d={`M ${x(p[0])-3} ${yt(p[1])} h 6 M ${x(p[0])} ${yt(p[1])-5} v 10`} stroke={colors[i]} strokeWidth="1.6"><title>{p[2]} censored</title></path>)}</g>)}
   <text x={L+(R-L)/2} y={B+42} textAnchor="middle" fontSize="15">Follow-up time (original unit)</text><text x="20" y={(T+B)/2} transform={`rotate(-90 20 ${(T+B)/2})`} textAnchor="middle" fontSize="15">Survival probability</text>
   {chart.curves.map((c,i)=><g key={i}><line x1={L} x2={L+23} y1={baseY+i*23} y2={baseY+i*23} stroke={colors[i]} strokeWidth="3"/><text x={L+30} y={baseY+5+i*23} fontSize="14">{compact(c.label,24)} (N={c.n}, events={c.events})<title>{c.label}</title></text></g>)}
   <text x={14} y={riskY-5} fontSize="15" fontWeight="bold">Number at risk</text>
   {chart.ticks.map((v,i)=><text key={i} x={175+i*(R-175)/4} y={riskY+17} fontSize="12" textAnchor="middle">{fmt(v)}</text>)}
   {chart.curves.map((c,i)=><g key={i}><text x={14} y={riskY+39+i*23} fontSize="13" fill={colors[i]}>{compact(c.label,13)}<title>{c.label}</title></text>{c.risk.map((n,j)=><text key={j} x={175+j*(R-175)/4} y={riskY+39+i*23} fontSize="13" textAnchor="middle">{n}</text>)}</g>)}
   </g>
  </svg>
  <div className="eval-metrics">{chart.curves.map(c=><div key={c.label}><small>{c.label} · 中位生存期</small><b>{c.median===null?'未达到':fmt(c.median)}</b></div>)}</div>
  <button className="analysis-auto" onClick={()=>download(svg.current,'KM-survival')}>下载 KM 矢量图 SVG</button>
  {chart.curves.some(c=>c.censors.length>300)&&<p className="clean-foot">图中删失标记抽样显示（每组最多 300），完整删失记录保存在 Sheet。</p>}
 </div>
}
export default function EvaluationPanel({getApi,ready,flash,onDemo}:{getApi:()=>Api|null;ready:boolean;flash:(m:string,e?:boolean)=>void;onDemo:()=>Promise<boolean>}){
 const [area,setArea]=useState(''),[header,setHeader]=useState(true),[cols,setCols]=useState<Col[]>([]),[bound,setBound]=useState<{wb:string;sheet:string;area:string}|null>(null);
 const [method,setMethod]=useState<'roc'|'km'>('roc'),[outcome,setOutcome]=useState(''),[event,setEvent]=useState<Scalar>(null),[score,setScore]=useState(''),[direction,setDirection]=useState<'high'|'low'>('high'),[thresholdMode,setThresholdMode]=useState<'youden'|'manual'>('youden'),[threshold,setThreshold]=useState(''),[time,setTime]=useState(''),[group,setGroup]=useState('');
 const [busy,setBusy]=useState(false),[error,setError]=useState(''),[result,setResult]=useState<Result|null>(null),[link,setLink]=useState<{wb:string;src:string;out:string;name:string}|null>(null);const lock=useRef(false);
 function reset(){setError('');setResult(null);setLink(null)}
 function scan(a:string,head=header){
  reset();setBound(null);setCols([]);setOutcome('');setEvent(null);setScore('');setTime('');setGroup('');
  try{const wb=getApi()?.getActiveWorkbook();if(!wb)throw new Error('没有活动工作簿');const sh=wb.getActiveSheet(),rng=resolveDataRange(sh,a);validateDataRange(sh,rng);const vals=rng.getValues(),columns:Col[]=[];
   for(let j=0;j<rng.getWidth();j++){const distinct=new Map<string,Scalar>();let many=false;for(let i=head?1:0;i<vals.length;i++){const v=vals[i][j] as Scalar;if(v===null||v===undefined||typeof v==='string'&&!v.trim())continue;distinct.set(JSON.stringify(v),v);if(distinct.size>20){many=true;break;}}const id=letter(rng.getColumn()+j);columns.push({id,name:head?String(vals[0][j]??'').trim()||id:id,levels:[...distinct.values()],many});}
   const actual=rng.getA1Notation();setArea(actual);setCols(columns);setBound({wb:wb.getId(),sheet:sh.getSheetId(),area:actual});return true;
  }catch(e){setError(String(e));return false;}
 }
 function selectArea(whole:boolean){try{const wb=getApi()?.getActiveWorkbook();if(wb)scan(selectedData(wb,whole));}catch(e){setError(String(e));}}
 function field(label:string,value:string,change:(v:string)=>void,exclude:string[]=[],optional=false){return <><label className="field-label">{label}</label><select aria-label={label} disabled={busy} value={value} onChange={e=>{reset();change(e.target.value)}}><option value="">{optional?'总体（不分组）':'请选择列'}</option>{cols.filter(c=>!exclude.includes(c.id)).map(c=><option key={c.id} value={c.id}>{c.id} · {c.name}</option>)}</select></>}
 const out=cols.find(c=>c.id===outcome);
 function chooseOutcome(v:string){setOutcome(v);setEvent(null);if(score===v)setScore('');if(time===v)setTime('');if(group===v)setGroup('')}
 async function run(){
  if(lock.current||!ready)return;lock.current=true;setBusy(true);reset();
  try{const wb=getApi()?.getActiveWorkbook();if(!wb)throw new Error('没有活动工作簿');const sh=wb.getActiveSheet();if(!bound||bound.wb!==wb.getId()||bound.sheet!==sh.getSheetId()||bound.area!==area)throw new Error('请为当前工作表重新识别区域');
   if(wb.getSheets().length>=50)throw new Error('最多 50 个 Sheet');const range=resolveDataRange(sh,area);validateDataRange(sh,range);const values=range.getValues(),before=JSON.stringify(values);
   const payload={selection:range.getA1Notation(),rows:Math.min(sh.getMaxRows(),20000),columns:Math.min(sh.getMaxColumns(),512),header,values,method,outcome,event,score:method==='roc'?score:'',direction,threshold_mode:thresholdMode,threshold:method==='roc'&&thresholdMode==='manual'?Number(threshold):null,time:method==='km'?time:'',group:method==='km'?group:''};
   const res=await fetch('/api/evaluation/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});const data=await res.json();if(!res.ok)throw new Error(typeof data.detail==='string'?data.detail:JSON.stringify(data.detail));
   const active=getApi()?.getActiveWorkbook();if(active?.getId()!==wb.getId()||active.getActiveSheet().getSheetId()!==sh.getSheetId()||JSON.stringify(range.getValues())!==before)throw new Error('源表或数据已变化，请重新分析');
   const output=resultSheet(active,method==='roc'?'ROC 评价':'KM 生存分析',data.table,data.table[0].length,true);
   setResult(data);setLink({wb:wb.getId(),src:sh.getSheetId(),out:output.getSheetId(),name:output.getSheetName()});flash('已生成 '+output.getSheetName());
  }catch(e){setError(e instanceof Error?e.message:String(e))}finally{lock.current=false;setBusy(false)}
 }
 function go(id:string){const wb=getApi()?.getActiveWorkbook();if(wb&&link&&wb.getId()===link.wb&&wb.getSheetBySheetId(id))wb.setActiveSheet(id);else setError('工作表已不存在')}
 const valid=!!bound&&!!outcome&&event!==null&&(method==='roc'?!!score&&(thresholdMode!=='manual'||threshold.trim()!==''&&Number.isFinite(Number(threshold))):!!time);
 return <div className="clean-controls analysis-controls evaluation-controls">
  <button className="clean-demo" disabled={!ready||busy} onClick={async()=>{if(await onDemo()){setHeader(true);if(scan('A1:H241',true)){setMethod('roc');setOutcome('B');setEvent('case');setScore('E');setDirection('high');setThresholdMode('youden');}}}}>打开模型评价模拟队列 ↗</button>
  <label className="field-label">数据区域</label><div className="target-row"><input aria-label="评价区域" value={area} placeholder="留空使用整表" disabled={busy} onChange={e=>{setArea(e.target.value);setBound(null);reset()}}/><button disabled={!ready||busy} onClick={()=>selectArea(false)}>选区</button><button disabled={!ready||busy} onClick={()=>selectArea(true)}>整表</button></div>
  <button className="analysis-auto" disabled={!ready||busy} onClick={()=>scan(area)}>识别区域变量</button><label className="context-option"><input type="checkbox" checked={header} disabled={busy} onChange={e=>{setHeader(e.target.checked);if(bound)scan(area,e.target.checked);}}/>第一行为表头</label>
  <label className="field-label">分析方法</label><select aria-label="评价方法" disabled={busy} value={method} onChange={e=>{setMethod(e.target.value as typeof method);setOutcome('');setEvent(null);setScore('');setTime('');setGroup('');reset()}}><option value="roc">ROC / 分类评价</option><option value="km">Kaplan–Meier / Log-rank</option></select>
  {field(method==='roc'?'真实二分类结局':'事件状态列',outcome,chooseOutcome,[method==='roc'?score:time,method==='km'?group:''])}
  <label className="field-label">{method==='roc'?'阳性值（编码为 1）':'事件值（编码为 1）'}</label><select aria-label={method==='roc'?'阳性值（编码为 1）':'事件值（编码为 1）'} disabled={busy||!out||out.many} value={event===null?'':JSON.stringify(event)} onChange={e=>{reset();setEvent(e.target.value?JSON.parse(e.target.value):null)}}><option value="">{out?.many?'水平太多，请检查状态列':'请选择具体水平'}</option>{out&&!out.many&&out.levels.map(v=><option key={JSON.stringify(v)} value={JSON.stringify(v)}>{String(v)} · {typeof v==='string'?'文本':typeof v==='boolean'?'布尔':'数值'}</option>)}</select>
  {method==='roc'?<>
   {field('评分 / 预测概率列',score,setScore,[outcome])}
   <label className="field-label">评分方向</label><select aria-label="评分方向" value={direction} disabled={busy} onChange={e=>{setDirection(e.target.value as typeof direction);reset()}}><option value="high">高分代表阳性</option><option value="low">低分代表阳性</option></select>
   <label className="field-label">分类阈值</label><select aria-label="阈值模式" value={thresholdMode} disabled={busy} onChange={e=>{setThresholdMode(e.target.value as typeof thresholdMode);reset()}}><option value="youden">Youden J 最大（探索性）</option><option value="manual">指定阈值</option></select>
   {thresholdMode==='manual'&&<input aria-label="手动阈值" type="number" step="any" value={threshold} disabled={busy} onChange={e=>{setThreshold(e.target.value);reset()}} placeholder="例如 0.5"/>}
  </>:<>
   {field('随访时间列',time,setTime,[outcome,group])}
   {field('分组列',group,setGroup,[outcome,time],true)}
  </>}
  <button className="result-button" disabled={!ready||busy||!valid} onClick={run}>{busy?'本地计算中…':'执行评价 · 生成 Sheet'}</button>
  <p className="clean-foot">{method==='roc'?'评分方向不自动反转 · DeLong 95% CI · 原表保留':'右删失 · Greenwood 95% CI · 全局 Log-rank · 原表保留'}</p>
  {error&&<div role="alert" className="reply clean-error">{error}</div>}
  {result&&<div className="plan-card"><strong>分析结果</strong><p>{result.message}</p>{link&&<><p className="sheet-success">已生成「{link.name}」</p><div className="plan-actions"><button onClick={()=>go(link.src)}>返回原表</button><button onClick={()=>go(link.out)}>查看结果表</button></div></>}<EvaluationPlot chart={result.chart}/><p className="clean-foot">完整曲线、统计指标及风险表保存在结果 Sheet。</p></div>}
 </div>
}
