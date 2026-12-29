import {Onboarding} from './Onboarding'
import {Configuration,Diagnostics} from './Diagnostics'
import {read,save} from '../lib/data'
import {configure,usePreferences} from '../stores/preferences'
import {resetBot} from '../stores/bot'
import {voice,preference} from '../lib/voice'
import {Permissions} from './Permissions'
import {Screen} from './Screen'
import {Offline} from './Offline'
import {Models} from './Models'
import {Memory} from './Memory'
import {VoiceSettings} from './VoiceSettings'
import {useEffect,useRef,useState} from 'react'
import {ChevronRight,RotateCcw,X,Check,Command} from 'lucide-react'
import {useShell,update,cycleTheme,type Panel} from '../stores/shell'
import {agents,themes,states} from '../lib/data'
import {api,type Core} from '../lib/ws'
import {openTool,pilot,selectAgent,toggleDock,useDesk} from '../stores/desk'
import {Button} from '../components/ui/button'

function Switch({name,note,on,change}:{name:string;note:string;on:boolean;change:(v:boolean)=>void}){
  return <label className="option-row"><span><strong>{name}</strong><small>{note}</small></span>
    <input type="checkbox" role="switch" aria-label={name} checked={on} onChange={e=>change(e.target.checked)}/></label>
}
function Settings({core}:{core:Core}){
  const {show,theme,setTheme}=useShell()
  const {locked,lastAuto,mode,guided,active,panes}=useDesk()
  const {speakFinance,autoTuck,playful,popTasks,localOnly,redact}=usePreferences()
  const [message,tell]=useState('')
  const [confirm,ask]=useState(false)
  const [auto,autoSet]=useState(()=>read('autoBriefing')==='on')
  const [section,select]=useState(()=>useShell.getState().diagnosticsPage?'Diagnostics':useShell.getState().memoryPage?'Memory':useShell.getState().voicePage?'Voice':'General')
  const areas=['General','Robot','Voice','Privacy','Memory','Models','Offline','Permissions','Diagnostics']
  const count=panes.filter(p=>p.kind==='task').length
  useEffect(()=>{update({voicePage:false,memoryPage:false,diagnosticsPage:false})},[])
  function local(on:boolean){
    voice.stop('',false)
    configure({localOnly:on})
    void api('settings','PUT',{key:'local_only',value:on}).then(()=>window.dispatchEvent(new Event('rexy-models'))).catch(()=>tell('Local setting changed. Server setting unavailable.'))
    if(on)preference({input:'auto',allowBrowser:false})
    voice.resumeWake()
  }
  return <div className="preferences">
    <nav aria-label="Settings categories">{areas.map(name=><button key={name} aria-pressed={section===name} onClick={()=>{select(name);tell('');ask(false)}}>{name}</button>)}</nav>
    <div className="settings" key={section}>
      {section==='General'&&<>
        <h3>Appearance</h3>
        <div className="choices">{themes.map(t=><button key={t} aria-pressed={theme===t} onClick={()=>setTheme(t)}>{t}</button>)}</div>
        <p>Auto uses Luminous Glass from 07:00 to 19:00 and Obsidian Gold overnight.</p>
        <Switch name="Speak Finance replies" note="Read cash flow cards aloud after typed requests." on={speakFinance} change={value=>configure({speakFinance:value})}/>
        <Configuration/>
        <Switch name="Morning briefing" note="Open on the first launch each day. Includes unread mail when connected." on={auto} change={value=>{autoSet(value);save('autoBriefing',value?'on':'off')}}/>
        <h3>Task windows</h3>
        <Switch name="Auto-pop task windows" note="Every request stays available in Tasks, even with pop-ups off." on={popTasks} change={v=>{
          configure({popTasks:v})
          if(!v)useDesk.setState({panes:panes.map(p=>p.kind==='task'&&!p.pin?{...p,mini:true}:p)})
        }}/>
        <h3>Profile &amp; connection</h3>
        <button className="settings-link" onClick={()=>show('welcome')}>Profile &amp; setup <ChevronRight size={16}/></button>
        <button className="settings-link" onClick={()=>{show(null);openTool('log')}}>System status · {core.mode.toUpperCase()} <ChevronRight size={16}/></button>
        <p>Model routing and agent tests are in Models. Connect Gmail and Calendar in Permissions. Screen sharing is opt-in.</p>
      </>}
      {section==='Robot'&&<>
        <h3>Agent robot</h3>
        <div className="options">
          <label>Active Agent<select aria-label="Active Agent" value={locked?active:-1} onChange={e=>selectAgent(+e.target.value===-1?null:+e.target.value)}>
            <option value="-1">Auto · {agents[lastAuto].name}</option>
            {agents.map((a,i)=><option key={i} value={i}>Manual · {a.name}</option>)}
          </select></label>
        </div>
        <Switch name="Playfulness" note="Eye tracking, spring motion and playful reactions." on={playful} change={playful=>configure({playful})}/>
        <Switch name="Auto-tuck" note="Peek after 2 seconds of typing or 1 minute of inactivity. Speech or help brings me back." on={autoTuck} change={autoTuck=>configure({autoTuck})}/>
        <button className="settings-link" onClick={()=>{toggleDock(false);resetBot();tell('Bot returned to its starting position.')}}>Reset bot position<RotateCcw size={15}/></button>
        <p>Drag to any edge or double-click to tuck. Hover or click to reveal.</p>
        <h3>Co-Pilot</h3>
        <div className="options">
          <label>Co-Pilot Mode<select aria-label="Co-Pilot Mode" value={mode} onChange={e=>pilot(e.target.value as typeof mode)}>
            <option>Auto pop-up</option><option>Manual only</option><option>Off</option>
          </select></label>
          <label>Suggestion detail<select aria-label="Suggestion detail" value={guided?'guided':'brief'} disabled={mode==='Off'}
            onChange={e=>pilot(mode,e.target.value==='guided')}>
            <option value="brief">Concise</option><option value="guided">Step by step</option>
          </select></label>
        </div>
      </>}
      {section==='Diagnostics'&&<Diagnostics core={core}/>}
      {section==='Permissions'&&<Permissions/>}
      {section==='Models'&&<Models core={core}/>}
      {section==='Offline'&&<Offline core={core}/>}
      {section==='Voice'&&<VoiceSettings/>}
      {section==='Memory'&&<Memory core={core}/>}
      {section==='Privacy'&&<>
        <h3>Privacy &amp; memory</h3>
        <Switch name="Local-only" note="Block cloud models and browser speech recognition. Use local Whisper for input and local voices for output." on={localOnly} change={local}/>
        <Switch name="PII redaction" note="Mask common emails, long numbers, PAN and UPI patterns in chat, replies and tasks. Audio and typed drafts stay unfiltered." on={redact} change={value=>{
          configure({redact:value})
          if(value){voice.stop('',false);core.redact();voice.resumeWake()}
        }}/>
        <p>Pattern matching can miss private details. Redacted text cannot be recovered by turning this off.</p>
        <h3>Current session</h3>
        <p>{count} tasks · {core.messages.length} chat messages. Use Memory for saved facts and history.</p>
        {!confirm?<Button variant="outline" onClick={()=>ask(true)}>Clear this session</Button>:
          <div className="confirm"><p>Clear chat, draft, task history and the current transcript? This also stops listening. Your recording and other preferences stay on this device.</p>
            <Button onClick={()=>{core.clearSession();ask(false);tell('Session cleared.')}}>Clear session</Button>
            <Button variant="outline" onClick={()=>ask(false)}>Cancel</Button></div>}
        <h3>Permissions</h3>
        <p>Use your browser’s site controls to change microphone access. Browser recognition requires separate permission in Voice and may send audio to the browser vendor.</p>
      </>}
      {message&&<p role="status">{message}</p>}
    </div>
  </div>
}

function Palette(){
  const [query,setQuery]=useState('')
  const {show}=useShell()
  const commands:[string,()=>void][]=[
    ['Orb focus',()=>update({chat:false})],['Full chat',()=>update({chat:true})],
    ['Daily briefing',()=>openTool('briefing')],['Diagnostics',()=>update({panel:'settings',diagnosticsPage:true})],['Cycle theme',cycleTheme],['Daily Ops',()=>openTool('calendar')],['Data Vault',()=>openTool('vault')],
    ['Screen review',()=>window.dispatchEvent(new Event('rexy-screen'))],['System status',()=>openTool('log')],
    ['Audit log',()=>openTool('audit')],['Memory',()=>update({panel:'settings',memoryPage:true})],['Notifications',()=>show('notices')],
    ['Tasks',()=>openTool('history')],['Settings',()=>show('settings')],['Set up Rexy',()=>show('welcome')],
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
  settings:'Settings',welcome:'Set up Rexy',palette:'Commands',agent:'Agent details',screen:'Screen review',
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
      {panel==='agent'&&<div className="guide">
        <Icon style={{color:agent.color}}/><h2>{agent.name}</h2><p>{agent.description}</p>
        <p>Preview the routing animation or open related sample data. Use Full Chat for local replies and traces.</p>
        <Button onClick={()=>update({preview:'routing',panel:null,chat:false})}>Preview routing</Button>
        <Button variant="outline" onClick={()=>(show(null),openTool('vault',agent.tab))}>View sample data</Button>
      </div>}
      {panel==='screen'&&<Screen core={core}/>}
      {panel==='approvals'&&<Memory core={core}/>}
      {panel==='notices'&&<div className="guide"><Check/><p>{!core.connected?'Local server disconnected. The interface is still available.':healthy?'No new notifications.':'Some storage services are unavailable. You can still use the shell.'}</p>
        <Button variant="outline" onClick={()=>{show(null);openTool('log')}}>System status</Button></div>}
    </div>
  </dialog>
}
