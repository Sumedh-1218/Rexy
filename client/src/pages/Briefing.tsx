import {useEffect,useState} from 'react'
import {ArrowUpRight,CalendarCheck,CloudSun,Mail,RefreshCw,Sunrise} from 'lucide-react'
import {api} from '../lib/ws'
import {read,save} from '../lib/data'
import {useShell} from '../stores/shell'
import {openTool} from '../stores/desk'
import {protect,usePreferences} from '../stores/preferences'
import {notify} from './Devices'

type Digest={date:string;weather:string|null;task_source:string;tasks:{title:string;due?:string}[]
  cash:{source:string;count:number;income:number;expenses:number;net:number}|null
  health:{source:string;date:string;sleep:number|null;steps:number|null}|null
  mail:{source:string;urgent:number;checked:number;examples:string[]}|null}
const money=new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',maximumFractionDigits:2})
function Ring({label,value,max}:{label:string;value:number|null;max:number}){
  return <div className="rl-ring">
    <svg viewBox="0 0 42 42" aria-hidden="true"><circle cx="21" cy="21" r="17"/>
      <circle cx="21" cy="21" r="17" pathLength="100" strokeDasharray={Math.min(100,Math.max(0,(value||0)*100/max))+' 100'}/></svg>
    <div><b>{value==null?'—':Number(value).toLocaleString('en-IN')}</b><small>{label}</small></div></div>
}

export function Briefing(){
  const local=usePreferences(s=>s.localOnly)
  const [data,set]=useState<Digest>()
  const [error,fail]=useState(false)
  const [key,refresh]=useState(0)
  useEffect(()=>{
    const c=new AbortController()
    fail(false);set(undefined)
    void api<Digest>('briefing?local_only='+local,'GET',undefined,c.signal).then(d=>{if(!c.signal.aborted)set(d)})
      .catch(()=>{if(!c.signal.aborted)fail(true)})
    const again=()=>refresh(k=>k+1)
    window.addEventListener('rexy-agenda',again)
    return ()=>{c.abort();window.removeEventListener('rexy-agenda',again)}
  },[key,local])
  const h=data?.health,f=data?.cash,m=data?.mail
  return <div className="briefing">
    <div className="rl-line"><b>{data?.date||'Today'} · Pune</b>
      <button className="rl-icon" aria-label="Refresh briefing" onClick={()=>refresh(key+1)}><RefreshCw/></button></div>
    {!data?<p role="status">{error?'Briefing unavailable. Start Rexy and refresh.':'Collecting your daily snapshot…'}</p>:<>
      {data.weather&&<div className="rl-weather"><CloudSun/>{data.weather}</div>}
      <section><button onClick={()=>openTool('calendar')}><CalendarCheck/>Priorities <ArrowUpRight/></button>
        {data.tasks.length?<ol>{data.tasks.map((t,i)=><li key={i}>{protect(t.title)} {t.due&&<time>{t.due}</time>}</li>)}</ol>:<p>No available tasks.</p>}
        <small>{data.task_source}</small></section>
      <section><button onClick={()=>openTool('vault',0)}>Cash flow <ArrowUpRight/></button>
        {f?<><strong className="rl-money">{money.format(f.net)}</strong>
          <p>{money.format(f.income)} in · {money.format(f.expenses)} out</p><small>{f.count} latest rows · {f.source}</small></>:<p>No verified ledger available.</p>}</section>
      <section><b><Mail/>Urgent mail</b>
        {m?<><p>{m.urgent} urgent among {m.checked} unread threads checked · {m.source}</p>
          {m.examples.map(subject=><small key={subject}>{subject}</small>)}</>:<p>Inbox unavailable or paused.</p>}</section>
      <section><button onClick={()=>openTool('vault',1)}>Health <ArrowUpRight/></button>
        {h?<><div className="rl-line"><Ring value={h.sleep} max={24} label="Hours slept"/><Ring value={h.steps} max={10000} label="Steps"/></div>
          <small>{h.date} · {h.source} · Scales 24 h / 10k steps</small></>:<p>No health measurements available.</p>}</section>
    </>}
  </div>
}

export function DailyTrigger(){
  const ready=useShell(s=>s.onboarded&&!s.panel)
  useEffect(()=>{
    const done=()=>{if(document.hidden)notify('A task has finished. Open Rexy to review it.')}
    window.addEventListener('rexy-task-done',done)
    return ()=>window.removeEventListener('rexy-task-done',done)
  },[])
  useEffect(()=>{
    if(!ready||read('autoBriefing')!=='on')return
    const today=new Date().toDateString()
    if(read('lastBriefing')===today)return
    save('lastBriefing',today)
    openTool('briefing')
    notify('Your daily briefing is open.')
  },[ready])
  return <button title="Daily Briefing" aria-label="Daily Briefing" onClick={()=>openTool('briefing')}><Sunrise/><span>Briefing</span></button>
}
