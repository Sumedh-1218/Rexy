import {useVoice,voice} from './lib/voice'
import {lazy,Suspense,useEffect,useRef,useState} from 'react'
import {Sun,Moon,Monitor,Bell,Settings2,Mic,Square,ScanLine,Command,ShieldCheck,
  AudioLines,MessagesSquare,Clock3,Network,LoaderCircle,Keyboard,UserRound} from 'lucide-react'
import {agents,themes} from './lib/data'
import {useShell,update,cycleTheme} from './stores/shell'
import {useCore} from './lib/ws'
import {Button} from './components/ui/button'
import {AgentRail} from './components/AgentRail'
import {ChatStream} from './components/ChatStream'
import {Workspace} from './pages/Workspace'
import {Panels} from './pages/Panels'
import type {OrbProps,OrbState} from './components/Orb'

const Orb=lazy(()=>import('./components/Orb'))
const captions:Record<OrbState,string>={
  idle:'Ready when you are',listening:'Listening preview',routing:'Routing preview',
  thinking:'Thinking preview',speaking:'Speaking preview',permission_gate:'Approval preview',offline:'Offline preview'
}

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
        voice.stop()
        if(panel)show(null)
        if(preview!=='idle')update({preview:'idle'})
        else if(chat&&!panel)update({chat:false})
        return
      }
      const mod=e.ctrlKey||e.metaKey
      const key=e.key.toLowerCase()
      if(mod&&key==='t'&&e.shiftKey){e.preventDefault();cycleTheme();return}
      if(panel)return
      if(mod){
        if(key==='k')show('palette')
        else if(key==='l')show('log')
        else if(key===',')show('settings')
        else if(e.shiftKey&&key==='s')show('screen')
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

function Wave({live}:{live:boolean}){
  const level=useVoice(s=>s.level)
  return <span className={'wave '+(live?'live':'')} aria-hidden="true">
    {Array.from({length:21},(_,i)=><i key={i} style={{height:(3+Math.sin(i*Math.PI/20)*(5+(live?level*18:9)*Math.abs(Math.sin(i*1.93))))+'px',animationDelay:-i*.12+'s'}}/>)}
  </span>
}

export default function App(){
  const {name,theme,setTheme,show,chat,preview,selected,onboarded}=useShell()
  const [clock,setClock]=useState(()=>new Date())
  const core=useCore()
  useShortcuts()
  useEffect(()=>{const timer=setInterval(()=>setClock(new Date()),1000);return ()=>clearInterval(timer)},[])
  useEffect(()=>{if(core.connected)core.signal(preview)},[preview,core.connected,core.signal])
  const hour=clock.getHours()
  const actual=theme==='auto'?hour>=7&&hour<19?'light':'dark':theme
  useEffect(()=>{document.documentElement.dataset.theme=actual},[actual])
  const greeting=hour<12?'morning':hour<17?'afternoon':'evening'
  const listening=preview==='listening'
  const active=preview==='routing'?[agents[selected].name]:[]
  const toggle=()=>voice.toggle()
  const phase=useVoice(s=>s.phase)
  const line=useVoice(s=>s.line)
  const note=useVoice(s=>s.note)
  const wake=useVoice(s=>s.wake)
  const alert=!core.connected||Object.values(core.services).some(v=>v!=='ok')
  return <main className="shell" onClickCapture={e=>{
    // Leave Space available after pointer clicks, keeping keyboard focus for Tab users.
    if(e.detail>0)(e.target as HTMLElement).closest('button')?.blur()
  }}>
    <header className="hud">
      <div className="flex items-center gap-3">
        <div className="brand"><img src="/rexy.svg" alt=""/>Rexy</div>
        <button onClick={()=>show('log')} className={'mode '+core.mode} title="Connection status"><i/>{core.mode}</button>
      </div>
      <div className="telemetry">
        <span className="cycle">Cycle {String(Math.floor((Date.UTC(clock.getFullYear(),clock.getMonth(),clock.getDate())-Date.UTC(clock.getFullYear(),0,0))/86400000)).padStart(3,'0')}</span>
        <span><Clock3/>{clock.toTimeString().slice(0,8)}</span>
        <span><Network/>{active.length}/8 active</span>
      </div>
      <div className="hud-tools">
        <nav className="segmented theme" aria-label="Theme">{themes.map((t,i)=>{
          const I=[Sun,Moon,Monitor][i]
          return <button key={t} aria-pressed={theme===t} aria-label={t+' theme'} title={['Luminous Glass','Deep Space Telemetry','Auto · 07–19'][i]} onClick={()=>setTheme(t)}><I/></button>
        })}</nav>
        <Button variant="icon" aria-label="Notifications" className={'relative '+(alert?'alert':'')} onClick={()=>show('notices')}><Bell/></Button>
        <Button variant="icon" aria-label="Settings" onClick={()=>show('settings')}><Settings2/></Button>
        <button className="profile" onClick={()=>show('welcome')} aria-label="Set up Rexy" title="Set up Rexy">
          {onboarded?name.charAt(0).toUpperCase():<><UserRound size={15}/><span>Set up</span></>}
        </button>
      </div>
    </header>
    <div className="layout">
      <AgentRail agents={agents.map(a=>({name:a.name,status:active.includes(a.name)?'active':'idle'}))} activeIds={active}
        onSelect={name=>update({selected:agents.findIndex(a=>a.name===name),panel:'agent'})}/>
      <section className="stage" aria-label="Rexy">
        <nav className="segmented views" aria-label="Center stage">
          <button onClick={()=>update({chat:false})} aria-pressed={!chat}><AudioLines/>Orb Focus</button>
          <button onClick={()=>update({chat:true})} aria-pressed={chat}><MessagesSquare/>Full Chat</button>
        </nav>
        {!chat&&<>
          <div className="scene">
            <Suspense fallback={<LoaderCircle className="animate-spin"/>}><ReactiveOrb theme={actual} state={preview} activeAgents={active} onPress={toggle}/></Suspense>
          </div>
          <div className="transcript" aria-live="polite">
            <h1 className={line?'words':''} title={line}>{line.length>52?'…'+line.slice(-50):line||
              (phase!=='idle'?phase==='listening'?'Listening…':'Thinking…':preview==='idle'?`Good ${greeting}, ${name}`:captions[preview])}</h1>
            <div><Wave live={listening||preview==='speaking'}/>
              {preview==='idle'&&!wake?<span>{note||captions.idle}</span>:
                <button onClick={()=>voice.stop()}>{wake&&phase==='idle'?'Wake on · ':phase!=='idle'?phase+' · ':''}Esc to stop</button>}
              <Wave live={listening||preview==='speaking'}/></div>
            {phase!=='idle'&&note&&<span className="voice-note">{note}</span>}
          </div>
        </>}
        <ChatStream core={core}/>
      </section>
      <Workspace/>
    </div>
    <footer className="commands">
      <div className="quick">
        <button onClick={()=>show('palette')} aria-label="Commands" title="Command palette (Ctrl+K)"><Command/><span>Commands</span><kbd>Ctrl K</kbd></button>
        <button onClick={()=>show('screen')} aria-label="Screen preview" title="Screen preview (Ctrl+Shift+S)"><ScanLine/><span>Screen</span></button>
      </div>
      <button className={'mic '+(listening?'recording':'')} onClick={toggle} aria-pressed={phase!=='idle'} title="Click to talk or hold Space. Esc cancels.">
        {phase!=='idle'?<><Square size={16}/>{phase==='listening'?'Finish':'Stop'}</>:<><Mic size={19}/>Hold <kbd>Space</kbd> to talk</>}
      </button>
      <div className="quick end">
        <button aria-label="Keyboard commands" className="keys" onClick={()=>show('palette')}><Keyboard/></button>
        <button onClick={()=>show('approvals')} aria-label="Pending approvals"><ShieldCheck/><span>Pending approvals</span><b>0</b></button>
      </div>
    </footer>
    <Panels core={core}/>
  </main>
}
