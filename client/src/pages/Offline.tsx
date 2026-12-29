import {useState} from 'react'
import {Cpu,Play,RefreshCw} from 'lucide-react'
import {api,type Core} from '../lib/ws'
import {useVoice} from '../lib/voice'

const labels:Record<string,string>={running:'Running',stopped:'Installed · stopped',
  not_detected:'Not installed or unavailable',invalid_host_or_response:'Check OLLAMA_HOST',checking:'Checking'}
export function Offline({core}:{core:Core}){
  const [busy,wait]=useState('')
  const [note,tell]=useState('')
  const voice=useVoice(s=>s.info)
  const p=core.providers,o=p?.ollama
  if(!p||!o)return <p>Start the local server to inspect local models.</p>
  const h=o.hardware
  const size=(n:number|null)=>n?n+' GiB':'unknown'
  const missing=o.preference&&!o.models.some(m=>m.name===o.preference)
  async function run(action:string,value?:string){
    wait(action);tell('')
    try{
      if(value!==undefined)await api('settings','PUT',{key:action,value})
      else{
        const res=await api<{message?:string}>('models/'+action,'POST')
        tell(res.message||'Provider check complete.')
      }
      window.dispatchEvent(new Event('rexy-models'))
    }catch(e){tell(e instanceof Error?e.message:'Reconnect to the server.')}
    finally{wait('')}
  }
  return <fieldset className="models memory offline-panel" disabled={!!busy}>
    <div className="model-line"><Cpu size={17}/><b>Local model</b><span className={'mode '+core.mode}><i/>{core.mode}</span></div>
    <div className="choices">{['auto','online','offline'].map(m=><button key={m} aria-pressed={p.requested===m}
      onClick={()=>void run('mode',m)}>{m}</button>)}</div>
    <p>{p.local_only?'Local-only privacy is overriding the router.':p.requested==='offline'?'Online model calls and browser recognition are paused.':
      !p.online.length?'No online keys. Rexy will use local tools and models.':p.available.length?'Eligible providers · '+p.available.join(', '):
      'No online provider ready. Check keys and free tiers in Models.'} Checks run every 60 seconds.</p>
    <div className="model-line"><b>Ollama</b><span>{labels[o.state]}</span>
      <button onClick={()=>void run('refresh')}><RefreshCw size={13}/>Refresh</button></div>
    <label>Model on this PC
      <select value={o.preference} onChange={e=>void run('ollama_model',e.target.value)}>
        <option value="">Auto · use configured model if installed</option>
        {missing&&<option disabled value={o.preference}>{o.preference} · missing</option>}
        {o.models.map(m=><option key={m.name} value={m.name} disabled={!m.chat}>
          {m.name}{m.size?' · '+(m.size/1073741824).toFixed(1)+' GiB':''}{!m.chat?' · non-chat':''}
        </option>)}
      </select>
    </label>
    {o.selected?<p>Selected · <strong>{o.selected}</strong> ({o.source})</p>:
      <p role="alert">{o.running?o.models.length?'No suitable chat model selected.':'Offline model not installed.':
        o.state==='stopped'?'Start Ollama, then refresh.':'Check the local Ollama installation and loopback address.'} Rexy is using local templates for offline replies.</p>}
    <button onClick={()=>void run('test-local')}><Play size={14}/>Test local model</button>
    <output aria-live="polite">{busy==='test-local'?'Waiting for Ollama…':busy?'Checking…':note}</output>
    <div className="model-line"><b>Device</b><span>RAM {size(h.ram_gib)} · VRAM {size(h.vram_gib)}</span></div>
    {h.gpu&&<p>{h.gpu}</p>}
    <div>Recommended download
      <code>ollama pull {o.recommended}</code>
      <details><summary>Other sizes and families</summary>
        {o.alternatives.map(tag=><code key={tag}>ollama pull {tag}</code>)}
      </details>
    </div>
    <p>Run one command in PowerShell while connected, then refresh. Rexy never downloads a model automatically. The test uses a fixed prompt on this PC.</p>
    <div className="model-line"><b>Local speech</b><span>{voice?.stt?'Whisper · '+voice.stt:'Whisper unavailable'}<br/>
      {voice?.providers.filter(v=>v!=='browser').join(' · ')||'Check system voices'}</span></div>
  </fieldset>
}
