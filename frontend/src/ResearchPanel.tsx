import {useState} from 'react';
import {type Api,type Scalar,resultSheet} from './resultSheet';
import {resolveDataRange,validateDataRange,selectedData} from './dataRange';
export type ResearchChart={kind:'box';title:string;boxes:{label:string;q1:number;median:number;q3:number;low:number;high:number;outliers:number[]}[]}|{kind:'heatmap';title:string;labels:string[];matrix:(number|null)[][];counts:number[][]};
type Result={table:Scalar[][];message:string;chart:ResearchChart|null};
const methods=[['table1','基线特征 Table 1'],['welch','Welch 独立样本 t 检验'],['paired_t','配对 t 检验'],['mannwhitney','Mann–Whitney U'],['wilcoxon','Wilcoxon 符号秩检验'],['anova','单因素 ANOVA'],['kruskal','Kruskal–Wallis'],['chi2','卡方检验'],['fisher','Fisher 精确检验'],['boxplot','分组箱线图'],['heatmap','相关性热图']];
const letter=(n:number)=>{let s='';for(n++;n>0;n=Math.floor((n-1)/26))s=String.fromCharCode(65+(n-1)%26)+s;return s;};
const val=(v:Scalar)=>v===null?'—':typeof v==='number'?Number(v.toPrecision(6)).toString():String(v);
export function ResearchPlot({chart}:{chart:ResearchChart}){
  if(chart.kind==='heatmap'){
    const n=chart.labels.length,size=Math.min(25,204/n),left=76,top=80,W=left+n*size+8,H=top+n*size+25;
    const color=(v:number|null)=>v===null?'#ddd':v>=0?`rgb(${Math.round(246-203*v)},${Math.round(247-119*v)},${Math.round(246-109*v)})`:`rgb(${Math.round(246+46*v)},${Math.round(247+177*v)},${Math.round(246+181*v)})`;
    return <div className="analysis-plot"><strong>{chart.title}</strong><svg role="img" aria-label={chart.title} viewBox={`0 0 ${W} ${H}`}>{chart.labels.map((l,i)=><g key={i}><text x={left+i*size+size/2} y={top-5} fontSize="8" textAnchor="start" transform={`rotate(-60 ${left+i*size+size/2} ${top-5})`}>{l.slice(0,14)}<title>{l}</title></text><text x={left-4} y={top+i*size+size*.65} fontSize="8" textAnchor="end">{l.slice(0,13)}<title>{l}</title></text></g>)}{chart.matrix.map((row,i)=>row.map((v,j)=><g key={i+':'+j}><rect x={left+j*size} y={top+i*size} width={size} height={size} fill={color(v)} stroke="white"><title>{chart.labels[i]} × {chart.labels[j]}: {v===null?'NA':v.toFixed(4)}, N={chart.counts[i][j]}</title></rect>{n<=8&&<text x={left+j*size+size/2} y={top+i*size+size*.65} fontSize="8" textAnchor="middle" fill={v!==null&&Math.abs(v)>.6?'white':'#203e36'}>{v===null?'—':v.toFixed(2)}</text>}</g>))}<text x={left} y={H-5} fontSize="9">−1 红　0 白　+1 绿</text></svg></div>
  }
  const b=chart.boxes;const points=b.flatMap(v=>[v.low,v.high,...v.outliers]),min=Math.min(...points),max=Math.max(...points);
  const W=280,H=175,L=36,R=8,T=12,B=40,s=(v:number)=>T+(max-v)/(max-min||1)*(H-T-B),step=(W-L-R)/b.length;
  return <div className="analysis-plot"><strong>{chart.title}</strong><svg role="img" aria-label={chart.title} viewBox={`0 0 ${W} ${H}`}><line x1={L} y1={T} x2={L} y2={H-B} stroke="#839b90"/>{[min,max].map((v,i)=><text key={i} x={L-3} y={s(v)+3} textAnchor="end" fontSize="9">{Number(v.toPrecision(3))}</text>)}{b.map((v,i)=>{const x=L+(i+.5)*step,w=Math.min(28,step*.58);return <g key={i}><line x1={x} x2={x} y1={s(v.low)} y2={s(v.high)} stroke="#285d4d"/><line x1={x-w/3} x2={x+w/3} y1={s(v.low)} y2={s(v.low)} stroke="#285d4d"/><line x1={x-w/3} x2={x+w/3} y1={s(v.high)} y2={s(v.high)} stroke="#285d4d"/><rect x={x-w/2} y={s(v.q3)} width={w} height={Math.max(1,s(v.q1)-s(v.q3))} fill="#b8d9c9" stroke="#285d4d"/><line x1={x-w/2} x2={x+w/2} y1={s(v.median)} y2={s(v.median)} stroke="#164a3d" strokeWidth="2"/>{v.outliers.map((o,j)=><circle key={j} cx={x} cy={s(o)} r={2} fill="#285d4d"/>) }<title>{v.label}: Median {v.median}</title>{b.length<=10&&<text x={x} y={H-B+14} textAnchor="middle" fontSize="8">{v.label.slice(0,9)}</text>}</g>})}</svg></div>;
}
export default function ResearchPanel({getApi,ready,flash,onDemo}:{getApi:()=>Api|null;ready:boolean;flash:(s:string,err?:boolean)=>void;onDemo:()=>Promise<boolean>}){
  const [target,setTarget]=useState(''),[header,setHeader]=useState(true),[action,setAction]=useState('table1'),[x,setX]=useState(''),[y,setY]=useState(''),[continuous,setContinuous]=useState<string[]>([]),[categorical,setCategorical]=useState<string[]>([]),[summary,setSummary]=useState('median'),[correlation,setCorrelation]=useState('spearman');
  const [cols,setCols]=useState<{id:string;name:string}[]>([]),[bound,setBound]=useState<{wb:string;sheet:string}|null>(null),[result,setResult]=useState<Result|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState(''),[link,setLink]=useState<{wb:string;source:string;id:string;name:string}|null>(null);
  function scan(area:string,hasHeader=header){
    try{
      const wb=getApi()?.getActiveWorkbook();if(!wb)throw new Error('无活动工作簿');
      const sh=wb.getActiveSheet(),range=resolveDataRange(sh,area);validateDataRange(sh,range);
      const first=sh.getRange(range.getRow(),range.getColumn(),1,range.getWidth()).getValues()[0];
      setTarget(range.getA1Notation());setCols(first.map((v,i)=>({id:letter(range.getColumn()+i),name:hasHeader?String(v??'').trim()||letter(range.getColumn()+i):letter(range.getColumn()+i)})));
      setBound({wb:wb.getId(),sheet:sh.getSheetId()});setError('');setX('');setY('');setContinuous([]);setCategorical([]);setResult(null);setLink(null);
    }catch(e){setError(String(e));setCols([]);setBound(null);}
  }
  function useSelection(whole:boolean){
    try{const wb=getApi()?.getActiveWorkbook();if(wb)scan(selectedData(wb,whole));}catch(e){setError(String(e));}
  }
  function toggle(id:string,values:string[],set:(v:string[])=>void,other?:string[],setOther?:(v:string[])=>void){set(values.includes(id)?values.filter(v=>v!==id):[...values,id]);if(other&&setOther)setOther(other.filter(v=>v!==id));}
  const isTable=action==='table1',heat=action==='heatmap',paired=['paired_t','wilcoxon'].includes(action);
  async function run(){
    setBusy(true);setError('');setResult(null);setLink(null);
    try{
      const wb=getApi()?.getActiveWorkbook();if(!wb)throw new Error('没有活动工作簿');
      const sh=wb.getActiveSheet();if(!bound||bound.wb!==wb.getId()||bound.sheet!==sh.getSheetId())throw new Error('请先为当前工作表识别数据区域');
      const range=resolveDataRange(sh,target);validateDataRange(sh,range);const values=range.getValues(),before=JSON.stringify(values);
      const res=await fetch('/api/research/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({selection:range.getA1Notation(),rows:Math.min(sh.getMaxRows(),20000),columns:Math.min(sh.getMaxColumns(),512),header,values,action,x,y,continuous,categorical,summary,correlation})});
      const data=await res.json();if(!res.ok)throw new Error(typeof data.detail==='string'?data.detail:JSON.stringify(data.detail));
      const active=getApi()?.getActiveWorkbook();if(active?.getId()!==wb.getId()||active.getActiveSheet().getSheetId()!==sh.getSheetId()||JSON.stringify(range.getValues())!==before)throw new Error('源表或数据已变化，请重新分析');
      const output=resultSheet(active,isTable?'Table 1':'科研统计结果',data.table,data.table[0].length,true);
      setResult(data);setLink({wb:wb.getId(),source:sh.getSheetId(),id:output.getSheetId(),name:output.getSheetName()});flash('已生成 '+output.getSheetName());
    }catch(e){setError(e instanceof Error?e.message:String(e));}finally{setBusy(false);}
  }
  function variable(label:string,value:string,set:(s:string)=>void){return <><label className="field-label">{label}</label><select aria-label={label} value={value} onChange={e=>set(e.target.value)} disabled={busy}><option value="">请选择变量</option>{cols.map(c=><option key={c.id} value={c.id}>{c.id} · {c.name}</option>)}</select></>;}
  return <div className="clean-controls analysis-controls research-controls">
    <button className="clean-demo" disabled={busy||!ready} onClick={async()=>{if(await onDemo()){setHeader(true);scan('A1:F13',true);setAction('table1');setX('B');setContinuous(['C','E']);setCategorical(['D']);}}}>打开科研模拟数据 ↗</button>
    <label className="field-label">分析区域</label><div className="target-row"><input aria-label="科研区域" placeholder="A1:D11" value={target} disabled={busy} onChange={e=>{setTarget(e.target.value);setBound(null);}}/><button disabled={!ready||busy} onClick={()=>useSelection(false)}>选区</button><button disabled={!ready||busy} onClick={()=>useSelection(true)}>整表</button></div>
    <button className="analysis-auto" disabled={!ready||busy} onClick={()=>scan(target)}>识别区域变量</button>
    <label className="context-option"><input type="checkbox" checked={header} disabled={busy} onChange={e=>{setHeader(e.target.checked);if(target)scan(target,e.target.checked);}}/>第一行为表头</label>
    <label className="field-label">统计方法</label><select aria-label="科研方法" disabled={busy} value={action} onChange={e=>{setAction(e.target.value);setX('');setY('');setContinuous([]);setCategorical([]);setResult(null);setLink(null);}}>{methods.map(([v,l])=><option key={v} value={v}>{l}</option>)}</select>
    {!heat&&variable(paired?'配对 X 列':'分组列',x,v=>{setX(v);setContinuous(continuous.filter(c=>c!==v));setCategorical(categorical.filter(c=>c!==v));})}
    {!isTable&&!heat&&variable(paired?'配对 Y 列':['chi2','fisher'].includes(action)?'分类变量':'数值变量',y,setY)}
    {(isTable||heat)&&<div className="research-vars"><div className="research-var-head"><span>变量</span><span>连续</span>{isTable&&<span>分类</span>}</div>{cols.filter(c=>heat||c.id!==x).map(c=><div key={c.id} className="research-var-row"><span title={c.name}>{c.id} · {c.name}</span><input aria-label={'连续变量 '+c.id} type="checkbox" checked={continuous.includes(c.id)} disabled={busy} onChange={()=>toggle(c.id,continuous,setContinuous,categorical,setCategorical)}/>{isTable&&<input aria-label={'分类变量 '+c.id} type="checkbox" checked={categorical.includes(c.id)} disabled={busy} onChange={()=>toggle(c.id,categorical,setCategorical,continuous,setContinuous)}/>}</div>)}</div>}
    {isTable&&<><label className="field-label">连续变量汇总 / 检验</label><select aria-label="连续变量汇总" value={summary} onChange={e=>setSummary(e.target.value)}><option value="median">中位数 [Q1, Q3] · 秩和检验</option><option value="mean">均值 ± SD · Welch / ANOVA</option></select></>}
    {heat&&<><label className="field-label">相关方法</label><select value={correlation} aria-label="热图相关方法" onChange={e=>setCorrelation(e.target.value)}><option value="spearman">Spearman</option><option value="pearson">Pearson</option></select></>}
    <button className="result-button" disabled={!ready||busy||!bound||(!heat&&!x)||(!isTable&&!heat&&!y)||(heat&&continuous.length<2)||(isTable&&!continuous.length&&!categorical.length)} onClick={run}>{busy?'统计计算中…':'执行科研统计 · 生成 Sheet'}</button>
    <p className="clean-foot">Python / SciPy 本地计算 · 不修改原数据</p>
    {error&&<div role="alert" className="reply clean-error">{error}</div>}
    {result&&<div className="plan-card"><strong>科研统计结果</strong><p>{result.message}</p>{link&&<><p className="sheet-success">已生成「{link.name}」</p><div className="plan-actions">{[[link.source,'返回原表'],[link.id,'查看结果表']].map(([id,label])=><button key={id} onClick={()=>{const wb=getApi()?.getActiveWorkbook();if(wb?.getId()===link.wb&&wb.getSheetBySheetId(id))wb.setActiveSheet(id);else setError('工作表已不存在');}}>{label}</button>)}</div></>}{result.chart&&<ResearchPlot chart={result.chart}/>}<div className="workflow-table"><table><thead><tr>{result.table[0].map((v,i)=><th key={i}>{val(v)}</th>)}</tr></thead><tbody>{result.table.slice(1,7).map((row,i)=><tr key={i}>{row.map((v,j)=><td key={j}>{val(v)}</td>)}</tr>)}</tbody></table></div></div>}
  </div>;
}
