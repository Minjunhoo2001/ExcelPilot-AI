import {useMemo,useState,useEffect,useRef} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {type Scalar} from './resultSheet';
import {Plot,type Chart} from './AnalysisPanel';
import {ResearchPlot,type ResearchChart} from './ResearchPanel';
import {ForestPlot,type ForestChart} from './RegressionPanel';
import {EvaluationPlot,type EvaluationChart} from './EvaluationPanel';
export type ReportChart=Chart|ResearchChart|ForestChart|EvaluationChart;
export type ReportFact={id:string;text:string;ref:string};
type ReportTable={title:string;headers:Scalar[];rows:Scalar[][];total_rows:number;note:string};
type ReportSection={index:number;step:number|null;title:string;method:string;message:string;narrative:string[];tables:ReportTable[];chart:boolean};
export type ReportData={methods:{step:number;action:string;parameters:string;before:number;after:number}[];facts:ReportFact[];sections:ReportSection[];limitations:string[];default_ids:string[]};
export type ReportAnalysis={name:string;table:Scalar[][];chart:ReportChart|null;message:string;step?:number;action?:string;warnings?:string[]};
export type ReportSnapshot={report:ReportData;analyses:ReportAnalysis[];logs:{step:number;action:string;target:string;before:number;after:number;message:string}[];original_rows:number;final_rows:number;source:'llm'|'rules';selection:string;sheetName:string;workbookName:string;instruction:string;created:string;sheetNames:string[]};
const esc=(s:unknown)=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]!));
const display=(v:Scalar,h?:Scalar)=>v===null?'—':typeof v==='number'?((String(h).includes('P 值')||String(h).includes('全局 P')||String(h).includes('分量 P'))&&v>=0&&v<.001?'<0.001':Number(v.toPrecision(6)).toString()):String(v);
const safeName=(s:string)=>s.replace(/[\\/:*?"<>|\x00-\x1f]/g,'_').trim().slice(0,70)||'ExcelPilot-Research';
function download(data:string,filename:string,type:string){
 const url=URL.createObjectURL(new Blob([data],{type}));const a=document.createElement('a');a.href=url;a.download=filename;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
export function ReportChartView({chart}:{chart:ReportChart}){
 return chart.kind==='roc'||chart.kind==='km'?<EvaluationPlot chart={chart}/>:chart.kind==='forest'?<ForestPlot chart={chart}/>:chart.kind==='box'||chart.kind==='heatmap'?<ResearchPlot chart={chart}/>:<Plot chart={chart}/>;
}
function figure(chart:ReportChart|null){
 if(!chart)return '';
 // React creates escaped SVG text; keep only the chart itself, not interactive controls.
 // Do not accept user-supplied HTML or SVG.
 const root=new DOMParser().parseFromString(renderToStaticMarkup(<ReportChartView chart={chart}/>),'text/html');
 const svg=root.querySelector('svg');if(!svg)return '';
 svg.setAttribute('xmlns','http://www.w3.org/2000/svg');svg.removeAttribute('style');
 svg.setAttribute('width','100%');svg.removeAttribute('height');
 // Only built-in plot elements; no foreignObject, links or event handlers.
 svg.querySelectorAll('script,foreignObject,a,image,use,iframe').forEach(n=>n.remove());
 [svg,...Array.from(svg.querySelectorAll('*'))].forEach(n=>Array.from(n.attributes).forEach(a=>{if(/^on/i.test(a.name)||/href|^src$/i.test(a.name))n.removeAttribute(a.name)}));
 return svg.outerHTML;
}
const reportCSS=`
*{box-sizing:border-box}body{margin:0;background:#f0f5f2;font-family:Arial,"Microsoft YaHei","PingFang SC",sans-serif;color:#233a34;font-size:14px;line-height:1.65}
main{max-width:1060px;background:white;margin:30px auto;padding:42px 54px;box-shadow:0 4px 24px #194c4312;border-radius:10px}
header{border-bottom:3px solid #236c57;padding-bottom:20px;margin-bottom:26px}h1{font-size:30px;line-height:1.22;margin:4px 0 12px;color:#173f35;overflow-wrap:anywhere}h2{font-size:21px;margin:30px 0 12px;border-bottom:1px solid #dce7df;padding-bottom:8px;color:#174d3d}h3{font-size:17px;color:#194c43;margin:24px 0 9px}h4{font-size:14px;color:#345c50;margin:16px 0 6px}p{margin:7px 0;overflow-wrap:anywhere}li{margin:5px 0;overflow-wrap:anywhere}.caption,.note{color:#526f63;font-size:12px}.meta{display:grid;grid-template-columns:1fr 1fr;gap:6px 20px;font-size:12px;overflow-wrap:anywhere}.meta b{color:#214f41}.metrics{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:18px 0}.metric{padding:12px 16px;background:#edf5f1;border:1px solid #dcebe2;border-radius:8px}.metric small{display:block;color:#536f63}.metric strong{font-size:25px;color:#17674e}.summary{background:#f3f8f5;border-left:4px solid #23785f;padding:10px 16px;margin:12px 0}.ref{font-size:11px;color:#607a6e}.table-wrap{overflow:auto;margin:9px 0 15px}table{border-collapse:collapse;width:100%;font-size:12px;color:#233a34;table-layout:auto;min-width:200px}th,td{vertical-align:top;padding:7px 9px;border-bottom:1px solid #e2ebe5;text-align:left;overflow-wrap:anywhere}th{background:#e8f2ed;color:#184d3c;font-weight:bold}tr:nth-child(even) td{background:#f9fbfa}figure{margin:16px auto 24px;max-width:740px;page-break-inside:avoid}figure svg{display:block;width:100%;height:auto;background:#fff}figcaption{font-size:12px;color:#526f63;text-align:center;margin-top:5px}code{font-size:12px;background:#f4f7f5;padding:2px 4px;white-space:pre-wrap;overflow-wrap:anywhere}.lim{padding:8px 14px;background:#fcf7eb;border-left:3px solid #b18b40}.footer{margin-top:40px;border-top:1px solid #e0e9e4;padding-top:10px;font-size:11px;color:#607a6e}
@media(max-width:720px){main{margin:0;padding:24px 20px;border-radius:0}.meta{grid-template-columns:1fr}.metrics{gap:4px}.metric{padding:7px 9px}.metric strong{font-size:20px}h1{font-size:25px}}
@page{size:A4;margin:14mm}
@media print{body{background:white;font-size:11pt}main{padding:0;margin:0;max-width:none;box-shadow:none}h2,h3,h4{break-after:avoid}table{font-size:9pt}th,td{padding:4px 5px}tr{break-inside:avoid}thead{display:table-header-group}figure{break-inside:avoid} .table-wrap{overflow:visible}.metric,.summary,th{print-color-adjust:exact;-webkit-print-color-adjust:exact}}
`;
function table(headers:Scalar[],rows:Scalar[][]){
 return '<div class="table-wrap"><table><thead><tr>'+headers.map(h=>'<th>'+esc(h)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map((v,j)=>'<td>'+esc(display(v,headers[j]))+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
}
function chosen(s:ReportSnapshot,ids:string[]){return ids.map(id=>s.report.facts.find(f=>f.id===id)).filter((v):v is ReportFact=>!!v)}
export function reportHtml(s:ReportSnapshot,title:string,ids:string[],organized:boolean,question:string){
 const r=s.report;const summary=chosen(s,ids);const sheet=(i:number)=>s.sheetNames[i+1]||s.analyses[i]?.name||'结果 Sheet';
 const body=r.sections.map((sec,i)=>{
    const blocks=sec.tables.map((tab,j)=>'<h4>表 '+sec.index+(sec.tables.length>1?'.'+(j+1):'')+' · '+esc(tab.title)+'</h4>'+table(tab.headers,tab.rows)+(tab.total_rows>tab.rows.length?'<p class="note">展示前 '+tab.rows.length+' / '+tab.total_rows+' 行；完整见结果 Sheet 与证据 JSON。</p>':'')+(tab.note?'<p class="note">'+esc(tab.note)+'</p>':'')).join('');
    const svg=figure(s.analyses[i]?.chart??null);
    return '<section><h3>'+sec.index+'. '+esc(sec.title)+'</h3><p class="caption">对应步骤 '+esc(sec.step??'—')+' · 结果 Sheet：'+esc(sheet(i))+'</p>'+sec.narrative.map(n=>'<p>'+esc(n)+'</p>').join('')+'<p class="note">'+esc(sec.message)+'</p>'+blocks+(svg?'<figure>'+svg+'<figcaption>图 '+sec.index+' · '+esc(s.analyses[i].chart?.title||sec.title)+'</figcaption></figure>':'')+'</section>';
 }).join('');
 const methodRows=r.methods.map(l=>[l.step,l.action,l.parameters,l.before,l.after]);
 return '<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; img-src data:;"><title>'+esc(title)+'</title><style>'+reportCSS+'</style></head><body><main><header><p class="caption">ExcelPilot AI · 科研分析报告</p><h1>'+esc(title)+'</h1><div class="meta"><span><b>工作簿：</b>'+esc(s.workbookName)+'</span><span><b>生成：</b>'+esc(s.created)+'</span><span><b>数据区域：</b>'+esc(s.sheetName)+'!'+esc(s.selection)+'</span><span><b>分析规划：</b>'+(s.source==='rules'?'本地规则':'本地 AI 规划，已确认')+'</span></div></header><div class="metrics"><div class="metric"><small>原始记录</small><strong>'+s.original_rows+'</strong></div><div class="metric"><small>清洗后记录</small><strong>'+s.final_rows+'</strong></div><div class="metric"><small>统计分析</small><strong>'+r.sections.length+'</strong></div></div>'+(question.trim()?'<h2>研究问题 / Objective</h2><p>'+esc(question)+'</p>':'')+'<h2>摘要 / Summary</h2><div class="summary"><p class="caption">'+(organized?'本地 AI 选择与排序已有证据，未生成新数值':'规则摘要 · 来自实际统计结果')+'</p><ul>'+summary.map(f=>'<li>'+esc(f.text)+' <span class="ref">['+esc(f.ref)+']</span></li>').join('')+'</ul></div><h2>方法 / Methods</h2><p>分析在本地 ExcelPilot AI 中按已确认的工作流执行。原始非空记录 '+s.original_rows+' 条，清洗后 '+s.final_rows+' 条。各统计步骤按实际有效案例计算，样本量可能不同。</p>'+r.sections.map(sec=>'<p><b>'+esc(sec.title)+'：</b>'+esc(sec.method)+'</p>').join('')+'<h3>分析指令</h3><p><code>'+esc(s.instruction)+'</code></p><h3>执行记录与实际参数</h3>'+table(['步骤','操作','字段/参数','操作前行数','操作后行数'],methodRows)+'<h2>结果 / Results</h2>'+(body||'<p>本次仅完成数据清洗或筛选，没有统计检验结果。</p>')+'<h2>局限性与复核 / Limitations</h2><div class="lim"><ul>'+r.limitations.map(x=>'<li>'+esc(x)+'</li>').join('')+'</ul></div><h2>可复核性 / Provenance</h2><p>本报告固定为确认时的分析快照。后续改动源表或结果表不会自动更新报告，请重新分析。数据和完整精度统计结果保存在导出的 XLSX；独立证据 JSON 保留原始统计表、图表数据及执行记录，不含完整清洗后数据副本。图表为内嵌 SVG。</p><p class="footer">ExcelPilot AI v1.0.0 · 本地生成 · 研究者需审核方法、假设和文本；不是自动完成的论文或临床诊断。</p></main></body></html>';
}
function markdown(s:ReportSnapshot,title:string,ids:string[],organized:boolean,question:string){
 const line=(v:unknown)=>String(v??'').replace(/\\/g,'\\\\').replace(/\|/g,'\\|').replace(/\r?\n/g,' ').replace(/</g,'&lt;').replace(/>/g,'&gt;');
 const mdtable=(h:Scalar[],rows:Scalar[][])=>'| '+h.map(line).join(' | ')+' |\n| '+h.map(()=> '---').join(' | ')+' |\n'+rows.map(r=>'| '+r.map((v,j)=>line(display(v,h[j]))).join(' | ')+' |').join('\n');
 let out='# '+line(title)+'\n\n工作簿：'+line(s.workbookName)+' · '+line(s.sheetName)+'!'+line(s.selection)+'\n\n生成时间：'+line(s.created)+'\n\n';
 if(question.trim())out+='## 研究问题 / Objective\n\n'+line(question)+'\n\n';
 out+='## 摘要 / Summary\n\n'+(organized?'本地 AI 组织的证据摘要':'规则摘要')+'\n\n'+chosen(s,ids).map(f=>'- '+line(f.text)+' ['+line(f.ref)+']').join('\n')+'\n\n## 方法 / Methods\n\n'+s.report.sections.map(sec=>'- **'+line(sec.title)+'**：'+line(sec.method)).join('\n')+'\n\n'+mdtable(['步骤','操作','字段/参数','原始 N','保留 N'],s.report.methods.map(l=>[l.step,l.action,l.parameters,l.before,l.after]))+'\n\n## 结果 / Results\n\n';
 for(const sec of s.report.sections){out+='### '+line(sec.title)+'\n\n'+sec.narrative.map(line).join('\n\n')+'\n\n'+line(sec.message)+'\n\n';for(const b of sec.tables){out+='#### '+line(b.title)+'\n\n'+mdtable(b.headers,b.rows)+'\n\n'+(b.total_rows>b.rows.length?'仅显示前 '+b.rows.length+' / '+b.total_rows+' 行，完整数据见证据 JSON 与结果 Sheet。\n\n':'')+(b.note?line(b.note)+'\n\n':'')}if(sec.chart)out+='图表见 HTML 报告及结果面板。\n\n';}
 out+='## 局限性与复核 / Limitations\n\n'+s.report.limitations.map(x=>'- '+line(x)).join('\n')+'\n\n报告固定为确认时快照；完整统计数据及执行记录见 XLSX 和证据 JSON。\n';return out;
}
export default function ReportPanel({snapshot,autoScroll=false}:{snapshot:ReportSnapshot;autoScroll?:boolean}){
 const [title,setTitle]=useState('科研数据分析报告'),[question,setQuestion]=useState(''),[ids,setIds]=useState(snapshot.report.default_ids),[ai,setAi]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState(''),[preview,setPreview]=useState(false);
 const reportRef=useRef<HTMLDivElement>(null);useEffect(()=>{if(autoScroll)reportRef.current?.scrollIntoView({block:"start",behavior:"smooth"})},[autoScroll]);
 const alive=useRef(true);useEffect(()=>{alive.current=true;return()=>{alive.current=false}},[]);
 const actualTitle=title.trim()||'科研数据分析报告';
 // Render only when requested; full charts may have 20,000 time/score points.
 const html=useMemo(()=>preview?reportHtml(snapshot,actualTitle,ids,ai,question):'', [preview,snapshot,actualTitle,ids,ai,question]);
 async function organize(){
  setBusy(true);setError('');
  try{const res=await fetch('/api/report/organize',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:actualTitle,facts:snapshot.report.facts})});const data=await res.json();if(!res.ok)throw new Error(typeof data.detail==='string'?data.detail:JSON.stringify(data.detail));const selected=data.selected_ids as string[];if(!Array.isArray(selected)||!selected.length||selected.length>6||new Set(selected).size!==selected.length||selected.some(id=>!snapshot.report.facts.some(f=>f.id===id)))throw new Error('摘要证据编号无效');if(alive.current){setIds(selected);setAi(true)}}
  catch(e){if(alive.current)setError((e instanceof Error?e.message:String(e))+'；当前摘要保留不变。')}finally{if(alive.current)setBusy(false)}
 }
 return <div className="report-controls plan-card" ref={reportRef}>
  <div className="plan-head"><strong>科研报告</strong><span>确认快照</span></div>
  <p className="clean-foot">基于已确认的 {snapshot.report.sections.length} 项分析 · 不修改工作簿</p>
  <label className="field-label">报告标题</label><input aria-label="报告标题" value={title} maxLength={160} disabled={busy} onChange={e=>setTitle(e.target.value)}/>
  <label className="field-label">研究问题（可选）</label><textarea aria-label="研究问题" rows={2} value={question} maxLength={800} disabled={busy} placeholder="例如：评价生物标志物区分能力" onChange={e=>setQuestion(e.target.value)}/>
  <div className="report-summary"><strong>摘要 · {ai?'AI 组织':'规则生成'}</strong>{chosen(snapshot,ids).map(f=><p key={f.id}>{f.text}<small>[{f.ref}]</small></p>)}</div>
  <div className="plan-actions"><button disabled={busy} onClick={()=>{setIds(snapshot.report.default_ids);setAi(false);setError('')}}>规则摘要</button><button disabled={busy} onClick={organize}>{busy?'AI 整理中…':'AI 组织摘要'}</button></div>
  <p className="clean-foot">本地 AI 仅选择已确认的证据编号，不修改统计结果。</p>
  {error&&<div role="alert" className="reply clean-error">{error}</div>}
  <button className="result-button" onClick={()=>setPreview(true)} disabled={busy}>预览科研报告</button>
  <div className="report-downloads"><button disabled={busy} onClick={()=>download(reportHtml(snapshot,actualTitle,ids,ai,question),safeName(actualTitle)+'.html','text/html;charset=utf-8')}>下载 HTML</button><button disabled={busy} onClick={()=>download(markdown(snapshot,actualTitle,ids,ai,question),safeName(actualTitle)+'.md','text/markdown;charset=utf-8')}>下载 Markdown</button><button disabled={busy} onClick={()=>download(JSON.stringify({version:'1.0.0',title:actualTitle,question,summary_ids:ids,summary_source:ai?'llm':'rules',...snapshot},null,2),safeName(actualTitle)+'-evidence.json','application/json;charset=utf-8')}>证据 JSON</button></div>
  <p className="clean-foot">HTML 自带图表，可离线打开并打印 PDF；完整统计表见 XLSX 和证据 JSON。请按需脱敏后分享。</p>
  {preview&&<div className="report-overlay" role="dialog" aria-modal="true" aria-label="科研报告预览"><div className="report-window"><div className="report-toolbar"><strong>科研报告预览</strong><div><button onClick={()=>download(html,safeName(actualTitle)+'.html','text/html;charset=utf-8')}>下载 HTML</button><button onClick={()=>{const blob=URL.createObjectURL(new Blob([html],{type:'text/html;charset=utf-8'}));window.open(blob,'_blank','noopener');setTimeout(()=>URL.revokeObjectURL(blob),60000)}}>新标签页打开 / 打印</button><button onClick={()=>setPreview(false)}>关闭预览</button></div></div><iframe title="科研报告正文" sandbox="" srcDoc={html}/></div></div>}
 </div>
}
