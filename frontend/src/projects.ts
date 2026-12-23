import {useEffect,useRef,useState} from 'react';
import type {IWorkbookData} from '@univerjs/core';

export type Project={id:string;name:string;created:string;updated:string;revision:number;sheet_count:number};
export type ProjectRevision={revision:number;created:string;name:string};
export type ProjectData={snapshot:IWorkbookData;warnings:string[];active_sheet:string;project:Project;loaded_revision:number};
type Content={snapshot:IWorkbookData;warnings:string[];active_sheet:string};
export const projectId=()=>crypto.randomUUID().replace(/-/g,'');
export async function projectRequest<T>(url:string,options?:RequestInit):Promise<T>{
 const res=await fetch('/api/projects'+url,options);
 if(!res.ok){const data=await res.json().catch(()=>({detail:res.statusText}));const e=new Error(typeof data.detail==='string'?data.detail:JSON.stringify(data.detail));Object.assign(e,{status:res.status});throw e;}
 return res.json();
}
type Active={id:string;revision:number;signature:string;unsaved:boolean};
export function useProjects(capture:()=>Content|null){
 const current=useRef<Active|null>(null),get=useRef(capture);get.current=capture;
 const inFlight=useRef<Promise<boolean>|null>(null),dirty=useRef(false),timer=useRef<ReturnType<typeof setTimeout>|null>(null),conflict=useRef(false),suspended=useRef(false);
 const [active,setActive]=useState<Project|null>(null),[status,setStatus]=useState('尚未保存'),[failed,setFailed]=useState(false);
 const [conflicted,setConflicted]=useState(false);
 function stopTimer(){if(timer.current!==null){clearTimeout(timer.current);timer.current=null;}}
 function attach(content:Content,project?:Project,saveInitially=false){
  stopTimer();conflict.current=false;setConflicted(false);dirty.current=saveInitially;
  current.current={id:project?.id||projectId(),revision:project?.revision||0,signature:JSON.stringify(content),unsaved:saveInitially};
  setActive(project||null);setFailed(false);setStatus(project?'本地已保存 · v'+project.revision:'尚未保存');
  if(saveInitially)schedule();
 }
 async function flush(force=false):Promise<boolean>{
  stopTimer();
  if(inFlight.current){const ok=await inFlight.current;if(!ok)return false;return flush(force);}
  const a=current.current;
  if(!a)return true;
  if(conflict.current)return false;
  let content:Content|null,signature:string;
  try{content=get.current();if(!content)return false;signature=JSON.stringify(content);}
  catch(e){dirty.current=true;setStatus('快照读取失败：'+String(e));setFailed(true);return false;}
  if(!force&&!a.unsaved&&signature===a.signature){dirty.current=false;setStatus(a.revision?'本地已保存 · v'+a.revision:'尚未保存');setFailed(false);return true;}
  if(force&&a.revision>0&&!a.unsaved&&signature===a.signature){dirty.current=false;return true;}
  setStatus('正在本地保存…');setFailed(false);
  const p=(async()=>{
   try{
    // Keep the captured revision and content immutable while a request is in flight.
    const result=await projectRequest<Project>('/'+a.id,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({...content,expected_revision:a.revision})});
    if(current.current===a){a.revision=result.revision;a.signature=signature;a.unsaved=false;setActive(result);setStatus('本地已保存 · v'+result.revision);setFailed(false);dirty.current=JSON.stringify(get.current())!==signature;}
    return true;
   }catch(e){if(current.current===a){dirty.current=true;conflict.current=(e as {status?:number}).status===409;setConflicted(conflict.current);setFailed(true);setStatus(e instanceof Error?e.message:String(e));}return false;}
  })();
  inFlight.current=p;
  try{return await p;}finally{inFlight.current=null;if(dirty.current&&!conflict.current&&!suspended.current)schedule(5000);}
 }
 function schedule(delay=1800){
  if(!current.current||suspended.current||conflict.current)return;
  if(!dirty.current)setStatus('有更改 · 等待自动保存');dirty.current=true;stopTimer();timer.current=setTimeout(()=>{timer.current=null;if(!suspended.current)void flush();},delay);
 }
 async function fork(){
  if(inFlight.current)await inFlight.current;
  const content=get.current();if(!content)return false;
  attach(content,undefined,true);
  return flush(true);
 }
 function suspend(v:boolean){suspended.current=v;if(v)stopTimer();else if(dirty.current)schedule();}
 useEffect(()=>{
  // The mutation event catches committed edits. A low-frequency reconciliation also covers
  // name changes, active sheet, and resource changes that bypass a normal mutation.
  const interval=setInterval(()=>{if(!suspended.current&&!conflict.current&&current.current&&!inFlight.current)void flush();},15000);
  const onHide=()=>{if(document.visibilityState==='hidden'&&dirty.current&&!suspended.current)void flush();};
  const before=(e:BeforeUnloadEvent)=>{if(dirty.current||inFlight.current){e.preventDefault();e.returnValue='';}};
  document.addEventListener('visibilitychange',onHide);window.addEventListener('beforeunload',before);
  return()=>{clearInterval(interval);stopTimer();document.removeEventListener('visibilitychange',onHide);window.removeEventListener('beforeunload',before);};
 },[]);
 return {active,status,failed,conflicted,attach,flush,schedule,fork,suspend};
}
