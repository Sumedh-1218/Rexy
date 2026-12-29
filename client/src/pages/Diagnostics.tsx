import {useEffect,useRef,useState} from 'react'
import {Activity,AudioLines,Check,ChevronDown,Copy,Play,SlidersHorizontal} from 'lucide-react'
import {api,type Core} from '../lib/ws'
import {useVoice,voice,Recognizer} from '../lib/voice'
import {usePreferences} from '../stores/preferences'
import {Microphone,micPermission,privacyHelp,type Probe} from './Devices'

type Percent={n:number;p50:number|null;p95:number|null}
type Snapshot={services:Record<string,string>;keys:Record<string,boolean>;available:string[];mode:string
  ollama:{running:boolean;state:string;selected:string;recommended:string}
  google:{configured:boolean;locked:boolean;paused:boolean;scopes:Record<string,string>}
  voice:{reference:boolean;wake:boolean;providers:string[];stt:string|null;browser:boolean}
  stats:{first_audio:Percent;barge_in:Percent};drops:number}
const snap=(signal:AbortSignal)=>api<Snapshot>('diagnostics','GET',undefined,signal)
const names={openrouter:'OpenRouter',gemini:'Gemini',groq:'Groq'}
const providers=(s:Snapshot)=>Object.entries(names).map(([k,name])=>name+' '+(s.keys[k]?'yes':'no')).join(' · ')
function google(s:Snapshot){
  const g=s.google
  const count=Object.values(g.scopes).filter(x=>x==='connected').length
  return g.locked?'Vault locked':!g.configured?'Mock':count?(g.paused?'Paused':'Connected')+' · '+count+'/4':'Configured · no active grants'
}
const ollama=(s:Snapshot)=>s.ollama.running?s.ollama.selected||'Running · no chat model':s.ollama.state==='stopped'?'Installed · stopped':'Not detected'
export function Configuration(){
  const [s,set]=useState<Snapshot>()
  useEffect(()=>{
    const c=new AbortController()
    void snap(c.signal).then(set).catch(()=>{})
    return ()=>c.abort()
  },[])
  return <section className="rl-config">
    <h3><SlidersHorizontal/>Configuration status</h3>
    {s?<><p>{providers(s)}</p>
      <div>Ollama <b>{ollama(s)}</b></div>
      <div>Voice reference <b>{s.voice.reference?'Found':'Missing or invalid'}</b></div>
      <div>Google <b>{google(s)}</b></div></>:<p>Waiting for the local API…</p>}
    <small>Setup guide · <code>docs/CONFIGURATION.md</code></small>
  </section>
}

const delay=(s:Percent)=>s.n?s.p50+' / '+s.p95+' ms':'No samples'
type Status='PASS'|'WARN'|'FAIL'
type Line=[string,Status,string,string]
function ping(signal:AbortSignal){
  return new Promise<boolean>(resolve=>{
    const socket=new WebSocket('ws://127.0.0.1:8765/ws?user_id=1')
    const done=(ok=false)=>{clearTimeout(timer);socket.close();resolve(ok)}
    const timer=setTimeout(()=>done(),2500)
    signal.addEventListener('abort',()=>done(),{once:true})
    socket.onopen=()=>socket.send('{"type":"ping"}')
    socket.onerror=()=>done()
    socket.onmessage=e=>{try{if(JSON.parse(e.data).type==='pong')done(true)}catch{done()}}
  })
}
export function Diagnostics({core}:{core:Core}){
  const [data,set]=useState<Snapshot>()
  const [tested,ready]=useState(false)
  const [busy,run]=useState(false)
  const [alive,health]=useState(false)
  const [pong,ws]=useState(false)
  const [grant,allow]=useState('')
  const [mic,meter]=useState<Probe>()
  const [heard,output]=useState('')
  const [copy,copied]=useState('')
  const pending=useRef<AbortController>()
  const tone=useRef<AudioContext>()
  const {prefs,localInput,note,phase,first}=useVoice()
  const settings=usePreferences()
  useEffect(()=>()=>{pending.current?.abort();void tone.current?.close().catch(()=>{})},[])
  async function check(){
    pending.current?.abort()
    const c=pending.current=new AbortController()
    run(true);copied('')
    const t=setTimeout(()=>c.abort(),6000)
    const [ok,connected,info,permission]=await Promise.all([
      fetch('http://127.0.0.1:8765/health',{signal:c.signal,cache:'no-store'}).then(r=>r.ok).catch(()=>false),
      ping(c.signal).catch(()=>false),snap(c.signal).catch(()=>undefined),micPermission()])
    clearTimeout(t)
    if(c!==pending.current)return
    health(ok);ws(connected);set(info);allow(permission);ready(true);run(false)
  }
  async function testTone(){
    try{
      const a=tone.current=new AudioContext()
      await a.resume()
      const osc=a.createOscillator(),gain=a.createGain()
      osc.frequency.value=520
      const time=a.currentTime
      gain.gain.setValueAtTime(0,time)
      gain.gain.linearRampToValueAtTime(.075,time+.025)
      gain.gain.linearRampToValueAtTime(0,time+.4)
      osc.connect(gain).connect(a.destination)
      osc.onended=()=>{output('tone');if(a.state!=='closed')void a.close();if(tone.current===a)tone.current=undefined}
      osc.start();osc.stop(time+.41)
    }catch{output('blocked')}
  }
  const rows:Line[]=[]
  const add=(...line:Line)=>rows.push(line)
  const start='Run Start-Rexy.cmd. Wait for FastAPI on port 8765, then refresh this page.'
  add('Backend',alive?'PASS':'FAIL',alive?'127.0.0.1:8765 reachable':'API unavailable',start)
  add('WebSocket',pong&&core.connected?'PASS':'FAIL',pong&&core.connected?'Connected · pong':'No active link','Reload the page. Check /ws on the local server and allow loopback in your browser.')
  const store=['postgres','redis'].map(k=>k+' '+(data?.services[k]||'unknown'))
  add('Storage',store.every(t=>t.endsWith(' ok'))?'PASS':'FAIL',store.join(' · '),'Start Docker Desktop. In the Rexy folder run docker compose up -d --wait, then rerun the check.')
  const g=grant==='denied'?grant:mic?.grant||grant
  add('Microphone',settings.micOff?'WARN':g==='granted'?'PASS':g==='denied'||g==='unavailable'?'FAIL':'WARN',settings.micOff?'Paused in Rexy':g||'Check needed',privacyHelp)
  add('Input level',mic?.level&&mic.level>=.05?'PASS':'WARN',mic?.level&&mic.level>=.05?'Signal detected':mic?'Silent or unavailable':'Test with the button below','Click Speak to test. Speak for five seconds. Check hardware mute, Windows Sound → Input and the selected microphone.')
  add('Audio output',heard==='yes'?'PASS':heard==='blocked'?'FAIL':'WARN',heard==='yes'?'Confirmed by listener':heard==='tone'?'Confirm if audible':'Try a tone or speech','Unmute Rexy and the tab. Check Windows Sound → Output. Install a local voice in Windows or use Piper.')
  const v=data?.voice
  const browser=!!(Recognizer&&prefs.allowBrowser&&v?.browser&&!localInput&&!settings.localOnly)
  const engine=prefs.input==='whisper_local'?'Loopback · verify by speaking':v?.stt&&prefs.input!=='browser'?'Whisper '+v.stt:browser&&prefs.input!=='faster_whisper'?'Web Speech':'No input engine'
  const wake=!!(prefs.wakeOn&&v?.wake&&!settings.micOff)
  add('Wake word',wake&&g==='granted'&&!engine.startsWith('No')&&!engine.includes('verify')?'PASS':'WARN',(wake?'Rexy · ':'Push-to-talk · ')+engine,'In Voice, select speech input and enable Rexy. Allow browser recognition only if you accept vendor processing. Try Test wake word or hold Space.')
  const display=typeof navigator.mediaDevices?.getDisplayMedia==='function'
  add('Screen capture',display?'PASS':'WARN',display?'Screen picker supported':'Upload or paste only','Open Permissions and try Test sharing. Press Ctrl+Shift+S or use paste in Screen review.')
  add('Online keys',data?.available.length?'PASS':'WARN',data?providers(data):'Unknown','Optional. Add a free provider in .env, restart and check Models. Local templates work without keys.')
  add('Ollama',data?.ollama.selected?'PASS':'WARN',data?ollama(data):'Unknown',data?'Optional. Start Ollama, run ollama pull '+data.ollama.recommended+' and use Offline → Test local model.':start)
  add('Voice sample',v?.reference?'PASS':'WARN',v?.reference?'Valid reference.wav':'Preset voice available','For optional cloning, save an authorized 3–30 second mono WAV in Voice. Install F5 separately.')
  add('Google',data?.google.locked?'FAIL':data?'PASS':'WARN',data?google(data):'Unknown','Mock is ready without keys. For real data, follow docs/CONFIGURATION.md and connect each scope under Permissions.')
  const a=data?.stats.first_audio,b=data?.stats.barge_in
  const fast=a?.p95!=null&&b?.p95!=null&&a.p95<=(data?.mode==='online'?1500:2000)&&b.p95<=200&&!data?.drops
  add('Voice p50 / p95',fast?'PASS':'WARN',a&&b?'First audio '+delay(a)+' · Barge-in '+delay(b)+' · Gaps '+data?.drops:'No readings','Try several voice turns and interrupt one by speaking. Keep the tab visible, try headphones and a local preset, then rerun.')
  const summary=['Rexy 1.0 · '+(data?.mode||'disconnected'),...rows.map(([name,status,detail])=>status+'  '+name+' · '+(name==='Ollama'?(data?.ollama.running?'Running':'Unavailable'):detail))].join('\n')
  return <section className="rl-check">
    <h3><Activity/>Self-check</h3>
    <p>Optional services can show warnings. Microphone and playback tests start only when you press their buttons.</p>
    <div className="rl-line"><button className="rl-btn strong" disabled={busy} onClick={()=>void check()}><Play/>{busy?'Checking…':'Run Self-Check'}</button>
      {tested&&<button className="rl-btn" onClick={async()=>{try{await navigator.clipboard.writeText(summary);copied('Copied')}catch{copied('Select and copy below')}}}><Copy/>Copy summary</button>}</div>
    {copy&&<small role="status">{copy}</small>}
    {copy&&copy!=='Copied'&&<textarea readOnly value={summary} onFocus={e=>e.target.select()}/>}
    <Microphone onResult={r=>{meter(r);allow(r.grant)}}/>
    <div className="rl-line">
      <button className="rl-btn" onClick={()=>void testTone()}><AudioLines/>Play test tone</button>
      <button className="rl-btn" onClick={()=>phase==='idle'?void voice.test(true):voice.stop('',false)}>{phase==='idle'?'Test TTS':'Stop'}</button>
      {(heard==='tone'||first!=null)&&<button className="rl-btn" onClick={()=>output('yes')}><Check/>I heard it</button>}
    </div>
    {note&&<small>{note}</small>}
    {tested&&rows.map(([name,status,detail,help])=><details className="rl-test" key={name}>
      <summary><b data-state={status}>{status}</b><span>{name}<small>{detail}</small></span><ChevronDown/></summary>
      <p>{help}</p></details>)}
  </section>
}
