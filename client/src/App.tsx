import {PermissionGate} from './components/PermissionGate'
import {useReviews,kill} from './stores/reviews'
import {discardShot} from './components/Findings'
import './actions.css'
import './release.css'
import {DailyTrigger} from './pages/Briefing'
import {useVoice,voice} from './lib/voice'
import {lazy,Suspense,useEffect,useRef,useState} from 'react'
import {Sun,Moon,Monitor,ScanLine,Settings,Mic,Square,Command,Activity,CalendarDays,Database,
  AudioLines,MessagesSquare,LoaderCircle,Layers,LifeBuoy,ArrowUp,UserRound} from 'lucide-react'
import {agents,themes} from './lib/data'
import {useShell,update,cycleTheme} from './stores/shell'
import {closeTop,hideHelp,showHelp,openTool,toggleDock,tray,useDesk} from './stores/desk'
import {useCore,type Core} from './lib/ws'
import {Reply} from './components/Reply'
import {Specialist} from './components/Mascot'
import {Windows} from './components/Windows'
import {Panels} from './pages/Panels'
import type {OrbProps,OrbState} from './components/Orb'

const Orb=lazy(()=>import('./components/Orb'))
function useShortcuts(){
  const held=useRef(false)
  useEffect(()=>{
    const down=(e:KeyboardEvent)=>{
      if(e.repeat&&held.current&&e.code==='Space'){e.preventDefault();return}
      if(e.repeat||e.isComposing)return
      const {panel,show,chat,preview}=useShell.getState()
      if(e.key==='Escape'){
        e.preventDefault()
        held.current=false
        if(useReviews.getState().queue.length||panel==='screen'||useDesk.getState().panes.some(p=>p.state==='running')){kill();return}
        if(useVoice.getState().phase!=='idle'||useVoice.getState().wake||preview!=='idle'){kill();return}
        if(panel)show(null)
        else if(useDesk.getState().dock)toggleDock(false)
        else if(useDesk.getState().hint&&!useDesk.getState().pinned)hideHelp()
        else if(!closeTop()&&chat)update({chat:false})
        return
      }
      if(useReviews.getState().queue.length)return
      const mod=e.ctrlKey||e.metaKey
      const key=e.key.toLowerCase()
      if(mod&&key==='t'&&e.shiftKey){e.preventDefault();cycleTheme();return}
      if(panel)return
      if(useDesk.getState().dock&&e.code==='Space')toggleDock(false)
      if(mod){
        if(key==='k')show('palette')
        else if(key==='l')openTool('log')
        else if(key===',')show('settings')
        else if(e.shiftKey&&key==='s')window.dispatchEvent(new Event('rexy-screen'))
        else return
        e.preventDefault()
      }else if(e.code==='Space'&&!(e.target as HTMLElement).closest('input,textarea,select,button,summary,[contenteditable]')){
        e.preventDefault();held.current=true;void voice.begin()
      }
    }
    const release=(e?:KeyboardEvent)=>{
      if(held.current&&(!e||e.code==='Space')){held.current=false;voice.release()}
    }
    const blur=()=>{if(held.current){held.current=false;voice.stop()}}
    window.addEventListener('keydown',down);window.addEventListener('keyup',release);window.addEventListener('blur',blur)
    return ()=>{window.removeEventListener('keydown',down);window.removeEventListener('keyup',release);window.removeEventListener('blur',blur)}
  },[])
}

function ReactiveOrb(props:OrbProps){
  const level=useVoice(s=>s.level)
  return <Orb {...props} audioAmplitude={level}/>
}

function Brand(){
  return <svg width="136" height="34" viewBox="0 0 155 36" role="img" aria-label="Rexy">
    <path fill="currentColor" d="M2 4h25c12 0 11 17-1 18l10 11H25L11 16h13a3 3 0 0 0 0-6H8zM2 14l8 9v10H2Z"/>
    <path fill="var(--accent2)" d="M2 14l8 9v10H2Z"/>
    <path d="M49 27V10h13q5 0 5 4.5T62 19H49m10 0 8 8M94 10H77v17h17M77 18h14m12-8 17 17m-17 0 17-17m9 0 10 10 10-10m-10 10v7" stroke="var(--text-1)" strokeWidth="3.6" strokeLinecap="square" strokeLinejoin="round" fill="none"/>
  </svg>
}

const labels:Record<OrbState,string>={
  idle:'Ready when you are',listening:'Listening…',routing:'Routing…',thinking:'Thinking…',
  speaking:'Speaking…',permission_gate:'Review needed',offline:'Offline'
}
function Transcript({state}:{state:OrbState}){
  const {phase,line,note,wake,level,warning}=useVoice()
  const active=phase!=='idle'||state!=='idle'||wake
  const label=wake&&phase==='idle'?'Wake on':state==='idle'?'Standby':state.replace('_',' ')
  return <div className="transcript" aria-live="polite">
    <div className="signal">
      {[0,1].map(i=><span className="trace" key={i}>{Array.from({length:19},(_,j)=><i key={j}
        style={{height:Math.round(2+(3+Math.abs(Math.sin(2.85*j+.8))*12)*(.28+j/24)*(1+level))+'px',animationDelay:-j*.16+'s'}}/>)}</span>)}
      <b>{label}</b>
    </div>
    <h1 className={line?'words':''} title={line}>{line.length>65?'…'+line.slice(-62):line||labels[state]}</h1>
    {warning?<button onClick={()=>{useVoice.setState({warning:''});voice.resumeAudio()}}>⚠ {warning}</button>:(note||active)&&<button onClick={()=>active?voice.stop():update({panel:'settings'})}>{note}{note&&active?' · ':''}{active?'Esc to stop':''}</button>}
  </div>
}
function Chat({core}:{core:Core}){
  const list=useRef<HTMLDivElement>(null)
  useEffect(()=>{const node=list.current;if(node)node.scrollTop=node.scrollHeight},[core.messages,core.stream])
  return <section className="messages surface" ref={list} role="log" aria-label="Full Chat">
    {!core.messages.length&&<div className="welcome">
      <MessagesSquare/><h2>Rexy Core</h2><p>Review your cash flow, check a schedule or share a goal.</p>
      <button onClick={()=>core.echo('Show schedule')}>Show schedule</button>
      <button onClick={()=>core.echo('What is cashflow and how do I control it?')}>Explain cash flow</button>
    </div>}
    {!!core.messages.length&&<button className="core-link new-chat" onClick={core.newChat}>＋ New conversation</button>}
    {core.messages.map((m,i)=><Reply key={m.trace_id??'m'+i} message={m}/>)}
    {core.stream&&<article className="bubble assistant"><small>Rexy</small>{core.stream}</article>}
  </section>
}
function Entry({core}:{core:Core}){
  const [input,write]=useState('')
  const field=useRef<HTMLInputElement>(null)
  useEffect(()=>write(''),[core.clearId])
  const phase=useVoice(s=>s.phase)
  const active=phase!=='idle'
  return <form className="entry surface" onSubmit={e=>{
    e.preventDefault()
    if(input.trim()&&core.echo(input.trim())){write('');field.current?.blur()}
  }}>
    <button type="button" title="Commands (Ctrl+K)" aria-label="Commands" className="command" onClick={()=>update({panel:'palette'})}><Command size={19}/></button>
    <input ref={field} aria-label="Message Rexy" value={input} maxLength={1000} onChange={e=>write(e.target.value)} placeholder="Message Rexy…"/>
    {input.trim()&&<button className="send" type="submit" aria-label="Send message"><ArrowUp size={21}/></button>}
    <span className="rule"/>
    <button className={'mic '+(active?'recording':'')} aria-pressed={active} type="button"
      aria-label={active?(phase==='listening'?'Finish':'Stop'):'Hold Space or click to talk'} title="Click to talk or hold Space" onClick={()=>voice.toggle()}>
      {active?<><Square size={15} fill="currentColor"/>{phase==='listening'?'Finish':'Stop'}</>:
        <><Mic size={19}/><span>Hold <kbd>Space</kbd></span></>}
    </button>
  </form>
}
function Footer({clock}:{clock:Date}){
  const {panes,mode}=useDesk()
  const total=panes.filter(p=>p.kind==='task'||p.mini&&p.kind!=='history').length
  return <footer className="foot">
    <button onClick={tray}><Layers/>Tasks <b>{total}</b></button>
    {mode!=='Off'&&<button onClick={()=>showHelp('general',true)}><LifeBuoy/>Co-Pilot</button>}
    <button onClick={()=>window.dispatchEvent(new Event('rexy-screen'))}><ScanLine/>Screen</button>
    <DailyTrigger/>
    <span className="foot-spacer"/>
    <time>{clock.toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit'})}</time>
    <span className="date">{clock.toLocaleDateString('en-GB',{weekday:'short',day:'2-digit',month:'short'})}</span>
  </footer>
}

export default function App(){
  const {name,theme,setTheme,show,chat,preview,onboarded,panel}=useShell()
  const agent=useDesk(s=>s.active)
  const [clock,setClock]=useState(()=>new Date())
  const core=useCore()
  const reviewing=useReviews(s=>s.queue.length>0)
  useEffect(()=>{
    function screen(){
      const d=useDesk.getState()
      if(d.locked&&d.active!==6||core.providers?.disabled_agents.includes('vision'))update({panel:'screen'})
      else core.echo('Look at my screen')
    }
    window.addEventListener('rexy-screen',screen)
    window.addEventListener('rexy-stop',discardShot)
    return ()=>{window.removeEventListener('rexy-screen',screen);window.removeEventListener('rexy-stop',discardShot)}
  })
  useEffect(()=>discardShot(),[core.clearId])
  useShortcuts()
  useEffect(()=>{
    const timer=setInterval(()=>setClock(new Date()),10000)
    function outside(e:PointerEvent){
      if(!(e.target as HTMLElement).closest('.specialist'))toggleDock(false)
    }
    document.addEventListener('pointerdown',outside)
    return ()=>{clearInterval(timer);document.removeEventListener('pointerdown',outside)}
  },[])
  useEffect(()=>{if(core.connected)core.signal(preview)},[preview,core.connected,core.signal])
  const hour=clock.getHours()
  const actual=theme==='auto'?hour>=7&&hour<19?'light':'dark':theme
  useEffect(()=>{document.documentElement.dataset.theme=actual},[actual])
  return <main className={reviewing?'shell reviewing':'shell'} onClickCapture={e=>{
    if(e.detail>0)(e.target as HTMLElement).closest('button')?.blur()
  }}>
    <div className="universe" aria-hidden="true"><div className="floor"/></div>
    <header className="hud">
      <div className="identity">
        <Brand/>
        <button className={'mode '+core.mode} onClick={()=>openTool('log')} title="Connection status"><i/>{core.mode}</button>
      </div>
      <nav className="launch" aria-label="Workspace">
        <button onClick={()=>openTool('calendar')}><CalendarDays/>Daily Ops</button>
        <button onClick={()=>openTool('vault')}><Database/>Data Vault</button>
        <button onClick={()=>openTool('log')}><Activity/>System Status</button>
      </nav>
      <div className="controls">
        <nav className="segmented theme" aria-label="Theme">{themes.map((t,i)=>{
          const Icon=[Sun,Moon,Monitor][i]
          return <button key={t} aria-pressed={theme===t} aria-label={t+' theme'} title={['Light','Dark','Auto · 07–19'][i]} onClick={()=>setTheme(t)}><Icon/></button>
        })}</nav>
        <button className="gear" aria-label="Settings" title="Settings" onClick={()=>show('settings')}><Settings size={21}/></button>
        <button className="profile" aria-label="Set up Rexy" title={onboarded?name:'Set up Rexy'} onClick={()=>show('welcome')}>
          {onboarded?name.charAt(0).toUpperCase():<UserRound size={19}/>}
        </button>
      </div>
    </header>
    <section className="stage">
      <nav className="segmented views" aria-label="View">
        <button onClick={()=>update({chat:false})} aria-pressed={!chat}><AudioLines/>Orb Focus</button>
        <button onClick={()=>update({chat:true})} aria-pressed={chat}><MessagesSquare/>Full Chat</button>
      </nav>
      {chat?<Chat core={core}/>:<>
        <div className="scene">
          <div className="core">
            <div className="beacon"/>
            <Suspense fallback={<LoaderCircle className="animate-spin"/>}>
              {panel!=='welcome'&&<ReactiveOrb theme={actual} state={reviewing?'permission_gate':preview} activeAgents={[agents[agent].name]} onPress={()=>voice.toggle()}/>}
            </Suspense>
          </div>
        </div>
        <Transcript state={reviewing?'permission_gate':preview}/>
      </>}
      <Entry core={core}/>
    </section>
    <Footer clock={clock}/>
    <Windows core={core}/>
    <Specialist/>
    <Panels core={core}/>
    <PermissionGate core={core}/>
  </main>
}
