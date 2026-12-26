import {VoiceSettings} from './VoiceSettings'
import {useEffect,useRef,useState} from 'react'
import {ArrowRight,ChevronRight,LockKeyhole,ShieldCheck,X,Check,ScanLine,Command} from 'lucide-react'
import {useShell,update,cycleTheme,type Panel} from '../stores/shell'
import {agents,themes,states} from '../lib/data'
import type {Core} from '../lib/ws'
import {Daily,DataVault} from './Workspace'
import {Button} from '../components/ui/button'

const steps=['Welcome','Your name','Voice sample','Permissions']
function Onboarding(){
  const {profile,name}=useShell()
  const [step,setStep]=useState(0)
  const [text,setText]=useState(name==='Friend'?'':name)
  return <form className="onboarding" onSubmit={e=>{
    e.preventDefault()
    if(step<3)setStep(step+1)
    else profile(text.trim()||'Friend')
  }}>
    <div className="flex gap-2 mb-6">{steps.map((s,i)=><i key={s} className={i<=step?'lit':''}/>)}</div>
    <small>STEP {step+1} / 4</small><h2>{steps[step]}</h2>
    <div className="guide" key={step}>
      {step===0&&<><img src="/rexy.svg" width="64" alt="Rexy"/><h3>One persona. Many minds. Always yours.</h3>
        <p>Explore the orb, sample workspace and local connection. Hold Space to speak. Press Esc to stop.</p></>}
      {step===1&&<><label htmlFor="name">What should Rexy call you?</label>
        <input id="name" className="field" maxLength={32} value={text} onChange={e=>setText(e.target.value)} placeholder="Friend"/>
        <p>Your name and preferences stay on this device.</p></>}
      {step===2&&<VoiceSettings/>}
      {step===3&&<><ShieldCheck/><h3>Private by default</h3><p>Mic access needs your permission. Wake listening is optional. Screen, calendar and mail access are off.</p></>}
    </div>
    <div className="flex justify-between mt-4">
      <Button type="button" variant="outline" disabled={!step} onClick={()=>setStep(step-1)}>Back</Button>
      <Button type="submit">{step===3?'Open workspace':'Next'} <ArrowRight size={16}/></Button>
    </div>
  </form>
}

function Settings({core}:{core:Core}){
  const {show,theme,setTheme}=useShell()
  const rows=[
    ['Permissions','Manage the mic via browser site permissions. Esc ends wake listening. Screen, mail and calendar are off.'],
    ['Mode',core.mode.toUpperCase()+' · Auto follows the server configuration. Online indicates a configured key only. No model calls.'],
    ['Memory','No saved conversations. Echo history clears on reload.'],
    ['Privacy','Local engines run on this PC. Browser recognition is opt-in and may use the internet.'],
    ['Data import and export','Sample tables are read-only. Only a voice reference can be uploaded.'],
    ['About','Rexy 0.3.0 · Voice and shell.']
  ]
  return <div className="settings">
    <h3>Appearance</h3>
    <div className="choices">{themes.map(t=><button key={t} aria-pressed={theme===t} onClick={()=>setTheme(t)}>{t}</button>)}</div>
    <p>Auto uses Luminous Glass from 07:00 to 19:00 and Deep Space Telemetry overnight.</p>
    <Button variant="outline" onClick={()=>show('welcome')}>Profile & setup <ChevronRight size={14}/></Button>
    <VoiceSettings/>
    {rows.map(([title,body])=><details key={title}><summary>{title}</summary><p>{body}</p></details>)}
  </div>
}

function Palette(){
  const [query,setQuery]=useState('')
  const {show}=useShell()
  const commands:[string,()=>void][]=[
    ['Orb focus',()=>update({chat:false})],['Full chat',()=>update({chat:true})],
    ['Cycle theme',cycleTheme],['Daily Ops',()=>show('calendar')],['Data Vault',()=>show('vault')],
    ['Screen preview',()=>show('screen')],['System status',()=>show('log')],
    ['Settings',()=>show('settings')],['Set up Rexy',()=>show('welcome')],
    ...states.map((preview):[string,()=>void]=>['Preview '+preview.replace('_',' '),()=>update({preview,chat:false})])
  ]
  const filtered=commands.filter(([s])=>s.toLowerCase().includes(query.toLowerCase()))
  function run(fn:()=>void){show(null);fn()}
  return <div className="palette">
    <input className="field" aria-label="Find a command" autoFocus placeholder="Find a command or orb state…" value={query}
      onChange={e=>setQuery(e.target.value)} onKeyDown={e=>{if(e.key==='Enter'&&filtered.length)run(filtered[0][1])}}/>
    {filtered.map(([title,fn])=><button key={title} onClick={()=>run(fn)}><Command size={14}/>{title}<ChevronRight size={14}/></button>)}
    {!filtered.length&&<p>No matching commands.</p>}
  </div>
}

const titles:Record<Exclude<Panel,null>,string>={
  settings:'Settings',welcome:'Set up Rexy',palette:'Commands',agent:'Agent details',screen:'Screen preview',
  approvals:'Pending approvals',log:'System status',vault:'Data Vault',calendar:'Daily Ops',notices:'Notifications'
}
export function Panels({core}:{core:Core}){
  const {panel,show,selected}=useShell()
  const ref=useRef<HTMLDialogElement>(null)
  useEffect(()=>{
    const element=ref.current
    if(!element||!panel)return
    element.showModal()
    element.querySelector<HTMLInputElement>('.palette input')?.focus()
    return ()=>element.close()
  },[panel])
  if(!panel)return null
  const agent=agents[selected], Icon=agent.icon
  const healthy=Object.values(core.services).every(v=>v==='ok')
  return <dialog key={panel} ref={ref} aria-labelledby="panel-title" className={"pop modal-"+panel}
    onCancel={e=>{e.preventDefault();show(null)}} onClick={e=>{if(e.target===e.currentTarget)show(null)}}>
    <div className="dialog-body">
      <header><h2 id="panel-title">{titles[panel]}</h2>
        <Button variant="icon" aria-label="Close panel" onClick={()=>show(null)}><X size={20}/></Button>
      </header>
      {panel==='welcome'&&<Onboarding/>}
      {panel==='settings'&&<Settings core={core}/>}
      {panel==='palette'&&<Palette/>}
      {panel==='calendar'&&<Daily expanded/>}
      {panel==='vault'&&<DataVault expanded/>}
      {panel==='agent'&&<div className="guide">
        <Icon style={{color:agent.color}}/><h2>{agent.name}</h2><p>{agent.description}</p>
        <p>Preview the routing animation or open related sample data. No agent runs in this build.</p>
        <Button onClick={()=>update({preview:'routing',panel:null,chat:false})}>Preview routing</Button>
        <Button variant="outline" onClick={()=>update({tab:agent.tab,panel:'vault'})}>View sample data</Button>
      </div>}
      {panel==='screen'&&<div className="guide"><ScanLine/><h3>Screen access is off</h3><p>This shortcut opens a preview. No screen content was captured.</p></div>}
      {panel==='approvals'&&<div className="guide"><LockKeyhole/><h3>No pending approvals</h3><p>External actions are disabled.</p>
        <Button onClick={()=>update({preview:'permission_gate',chat:false,panel:null})}>Preview approval ring</Button></div>}
      {panel==='notices'&&<div className="guide"><Check/><p>{!core.connected?'Local server disconnected. The interface is still available.':healthy?'No new notifications.':'Some storage services are unavailable. You can still use the shell.'}</p>
        <Button variant="outline" onClick={()=>show('log')}>System status</Button></div>}
      {panel==='log'&&<div className="diagnostics">
        {Object.entries({WebSocket:core.connected?'Connected':'Disconnected',PostgreSQL:core.services.postgres,
          Redis:core.services.redis,'Last pong':core.lastPong,'Server orb':core.reported,'Mode':core.mode}).map(([k,v])=>
            <div key={k}><span>{k}</span><strong>{v}</strong></div>)}
        <p>The server checks storage every five seconds. The orb and sample tables work independently.</p>
      </div>}
    </div>
  </dialog>
}
