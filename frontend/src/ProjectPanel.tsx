import {useEffect,useState} from 'react';
import {Archive, Clock, FolderOpen, RefreshCw, Trash2, X} from 'lucide-react';
import {projectRequest,type Project,type ProjectRevision} from './projects';
const date=(s:string)=>new Date(s).toLocaleString();
export default function ProjectPanel({active,onClose,onOpen,onSave}:{active:string|null;onClose:()=>void;onOpen:(p:Project,revision?:number)=>Promise<boolean>;onSave:()=>Promise<boolean>}){
 const [projects,setProjects]=useState<Project[]>([]),[history,setHistory]=useState<{id:string;items:ProjectRevision[]}|null>(null),[loading,setLoading]=useState(true),[error,setError]=useState(''),[search,setSearch]=useState('');
 async function refresh(){setLoading(true);setError('');try{setProjects((await projectRequest<{projects:Project[]}>('')).projects);}catch(e){setError(String(e));}finally{setLoading(false);}}
 useEffect(()=>{void refresh();},[]);
 async function showHistory(p:Project){if(history?.id===p.id){setHistory(null);return;}setLoading(true);setError('');try{setHistory({id:p.id,items:(await projectRequest<{revisions:ProjectRevision[]}>('/'+p.id+'/revisions')).revisions});}catch(e){setError(String(e));}finally{setLoading(false);}}
 async function remove(p:Project){if(!window.confirm('永久删除「'+p.name+'」以及它的所有本地历史版本？原始 Excel 文件不受影响。'))return;setLoading(true);try{await projectRequest('/'+p.id+'?expected_revision='+p.revision,{method:'DELETE'});setHistory(null);await refresh();}catch(e){setError(String(e));setLoading(false);}}
 async function open(p:Project,rev?:number){setLoading(true);setError('');try{if(await onOpen(p,rev))onClose();else setError('未能切换，请检查当前工作簿保存状态。');}catch(e){setError(String(e));}finally{setLoading(false);}}
 return <div className="project-overlay" role="dialog" aria-modal="true" aria-label="本地项目管理">
  <section className="project-window">
   <header><div className="project-icon"><Archive size={24}/></div><div><h2>本地项目</h2><p>自动保存的工作簿与最近 12 个版本</p></div><button className="project-close" aria-label="关闭项目管理" onClick={onClose}><X size={20}/></button></header>
   <div className="project-actions"><input aria-label="搜索项目" placeholder="搜索工作簿名称" value={search} onChange={e=>setSearch(e.target.value)}/><button disabled={loading} onClick={refresh}><RefreshCw size={15}/> 刷新</button><button disabled={loading} onClick={async()=>{if(await onSave())await refresh();}} className="project-primary">保存当前</button></div>
   {error&&<p className="project-error" role="alert">{error}</p>}
   <div className="project-list">{loading&&projects.length===0?<p className="project-empty">正在读取本地项目…</p>:projects.filter(p=>p.name.toLowerCase().includes(search.toLowerCase())).length===0?<p className="project-empty">没有匹配的本地项目。保存当前工作簿即可创建一个。</p>:projects.filter(p=>p.name.toLowerCase().includes(search.toLowerCase())).map(p=><article key={p.id}>
    <div className="project-row"><div className="project-file"><FolderOpen size={21}/></div><div className="project-meta"><strong>{p.name}</strong><small>{p.sheet_count} 个 Sheet · v{p.revision} · {date(p.updated)}</small></div>{active===p.id?<span className="project-current">当前</span>:<button disabled={loading} onClick={()=>open(p)}>打开</button>}<button disabled={loading} onClick={()=>showHistory(p)}><Clock size={14}/> 历史</button><button className="project-delete" disabled={loading||active===p.id} aria-label={'删除 '+p.name} title={active===p.id?'先切换到其他项目':'删除项目与历史'} onClick={()=>remove(p)}><Trash2 size={16}/></button></div>
    {history?.id===p.id&&<div className="project-history">{history.items.map(v=><div key={v.revision}><span>v{v.revision} · {date(v.created)} {v.revision===p.revision?'（最新）':''}</span><button disabled={loading} onClick={()=>open(p,v.revision)}>恢复为副本</button></div>)}</div>}
   </article>)}</div>
   <footer>项目仅在本机保存，不会覆盖原文件。历史恢复创建独立副本。</footer>
  </section>
 </div>;
}
