import {useEffect,useRef,useState} from 'react'
import {Briefing} from '../pages/Briefing'
import {VoiceMetrics} from './VoiceMetrics'
import {TaskShot} from './Findings'
import {Audit,Connections} from '../pages/Permissions'
import {Activity,ArrowUpRight,CalendarDays,CheckCircle2,CircleAlert,Database,
  History,LoaderCircle,Minus,Pin,PinOff,X} from 'lucide-react'
import {update} from '../stores/shell'
import {agents} from '../lib/data'
import type {Core} from '../lib/ws'
import {bounds,dismiss,patch,raise,restore,useDesk,type Pane} from '../stores/desk'
import {Daily,DataVault} from '../pages/Workspace'

function HistoryList(){
  const all=useDesk(s=>s.panes).filter(p=>p.kind!=='history'&&(p.kind==='task'||p.mini||!p.closed)).reverse()
  function reopen(item:Pane){
    restore(item)
    const tray=useDesk.getState().panes.find(t=>t.kind==='history')
    if(tray&&!tray.pin)dismiss(tray)
  }
  return <div className="history-list">
    {all.length===0&&<p>No tasks yet. Send a message or open a workspace tool.</p>}
    {all.map(v=><button key={v.id} onClick={()=>reopen(v)}>
      <span><b>{v.kind==='task'?agents[v.agent].name:v.title}</b>
        <small>{v.kind==='task'?v.state:v.mini?'Minimized':'Open'} · {new Date(v.started).toLocaleTimeString()}</small>
        {v.query&&<span>{v.query}</span>}</span><ArrowUpRight size={16}/>
    </button>)}
  </div>
}
function Result({p}:{p:Pane}){
  const [fresh,setFresh]=useState(Date.now()-p.started<360)
  useEffect(()=>{const t=setTimeout(()=>setFresh(false),360);return ()=>clearTimeout(t)},[])
  const pending=p.state==='running'||fresh,fail=p.state==='failed'
  const Icon=pending?LoaderCircle:fail?CircleAlert:CheckCircle2
  return <div className="result" role="status">
    <div className={fail?'negative':pending?'':'positive'}><Icon size={15} className={pending?'animate-spin':''}/>
      {pending?p.phase||'Routing':fail?'Attention':p.review?'Review needed':'Complete'}<span>·</span>{agents[p.agent].name}</div>
    <p>{pending?p.query:p.summary.slice(0,135)+(p.summary.length>135?'…':'')}</p>
    <TaskShot id={p.id}/>
    {!pending&&<small><button className="core-link" onClick={()=>{dismiss(p,true);update({chat:true})}}>{p.review?'Review':'Full chat'}</button> · {p.voice?'Voice':'Text'} · {new Date(p.started).toLocaleTimeString()}</small>}
  </div>
}

function WindowCard({p,core}:{p:Pane;core:Core}){
  const kind=p.kind,close=()=>dismiss(p)
  const drag=useRef<{start:Pane;x:number;y:number;size:boolean}>()
  function move(dx:number,dy:number,size:boolean,from=p){
    patch(p.id,bounds(size?{...from,w:from.w+dx,h:from.h+dy}:{...from,x:from.x+dx,y:from.y+dy}))
  }
  const handle=(size:boolean)=>({
    onPointerDown:(e:React.PointerEvent<HTMLElement>)=>{
      if(e.button!==0||(!size&&(e.target as HTMLElement).closest('button')))return
      e.currentTarget.setPointerCapture(e.pointerId)
      drag.current={start:p,x:e.clientX,y:e.clientY,size}
    },
    onPointerMove:(e:React.PointerEvent<HTMLElement>)=>{
      const d=drag.current
      if(d&&e.currentTarget.hasPointerCapture(e.pointerId))move(e.clientX-d.x,e.clientY-d.y,d.size,d.start)
    },
    onLostPointerCapture:()=>{drag.current=undefined},
    onKeyDown:(e:React.KeyboardEvent<HTMLElement>)=>{
      if(e.target!==e.currentTarget||!e.key.startsWith('Arrow'))return
      e.preventDefault()
      move(e.key==='ArrowRight'?15:e.key==='ArrowLeft'?-15:0,e.key==='ArrowDown'?15:e.key==='ArrowUp'?-15:0,size)
    }
  })
  const Icon=kind==='task'?agents[p.agent].icon:
    {briefing:CalendarDays,audit:History,vault:Database,log:Activity,calendar:CalendarDays,history:History}[kind]
  return <section role="region" aria-label={p.title} className={'surface float kind-'+kind}
    style={{left:p.x,top:p.y,width:p.w,height:p.h,zIndex:20+p.z+(kind==='history'?200000:p.pin?100000:0)}}
    onPointerDownCapture={()=>raise(p.id)} onFocusCapture={()=>raise(p.id)}>
    <header {...handle(false)} tabIndex={0} title="Drag or use arrow keys to move">
      <Icon size={17}/><strong>{p.title}</strong>
      <button aria-label={p.pin?'Unpin':'Pin'} aria-pressed={p.pin} onClick={()=>patch(p.id,{pin:!p.pin})}>
        {p.pin?<PinOff/>:<Pin/>}</button>
      <button aria-label="Minimize" onClick={()=>dismiss(p,true)}><Minus/></button>
      <button aria-label="Close window" onClick={close}><X/></button>
    </header>
    <div className="float-content">
      {kind==='briefing'&&<Briefing/>}
      {kind==='audit'&&<Audit/>}
      {kind==='calendar'&&<Daily/>}
      {kind==='vault'&&<DataVault onDone={close}/>}
      {kind==='history'&&<HistoryList/>}
      {kind==='task'&&<Result p={p}/>}
      {kind==='log'&&<div className="diagnostics">
        {Object.entries({WebSocket:core.connected?'Connected':'Disconnected',PostgreSQL:core.services.postgres,
          Redis:core.services.redis,'Last pong':core.lastPong,'Server orb':core.reported,Mode:core.mode,
          Ollama:core.providers?.ollama?.selected||(core.providers?.offline.includes('ollama')?'Available':'Local templates')}).map(([k,v])=>
          <div key={k}><span>{k}</span><strong>{v}</strong></div>)}
        <button className="core-link" onClick={()=>update({panel:'settings',diagnosticsPage:true})}>Open Diagnostics →</button>
        <VoiceMetrics/>
        <Connections/>
      </div>}
    </div>
    <button {...handle(true)} aria-label="Resize window" title="Drag or use arrow keys to resize" className="resizer"/>
  </section>
}
export function Windows({core}:{core:Core}){
  const panes=useDesk(s=>s.panes)
  useEffect(()=>{
    const resize=()=>useDesk.setState(s=>({panes:s.panes.map(p=>({...p,...bounds(p)}))}))
    window.addEventListener('resize',resize)
    return ()=>window.removeEventListener('resize',resize)
  },[])
  return <div className="windows">{panes.filter(p=>!p.mini&&!p.closed).map(p=><WindowCard key={p.id} p={p} core={core}/>)}</div>
}
