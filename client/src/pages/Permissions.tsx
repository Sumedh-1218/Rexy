import {DeviceControls} from './Devices'
import {useCallback,useEffect,useState} from 'react'
import {CalendarDays,Mail,ShieldCheck} from 'lucide-react'
import {api} from '../lib/ws'
import {voice,preference,useVoice,Recognizer} from '../lib/voice'
import {openTool} from '../stores/desk'
import {usePreferences,configure} from '../stores/preferences'
import type {Decision} from '../stores/reviews'

const names={read:'Email read',send:'Email send',calendar_read:'Calendar read',calendar_write:'Calendar write',
  microphone:'Microphone',screen:'Screen',files:'Files'}
type Key=keyof typeof names
export type Status={configured:boolean;paused:boolean;locked:boolean;timeout:number;blur:boolean;
  permissions:Record<Key,{mode:'mock'|'connected'|'device';last?:string;enabled:boolean}>}
const apiRoot='http://127.0.0.1:8765/api/'
const fmt=(ts?:string)=>ts?new Date(ts).toLocaleString('en-IN',{dateStyle:'short',timeStyle:'short'}):'No recent use'

function useAccess(){
  const [status,set]=useState<Status>()
  const [latest,audit]=useState<string>()
  const [error,tell]=useState('')
  const load=useCallback(async()=>{
    try{
      const data=await api<Status>('permissions')
      set(data)
      audit((await api<Decision[]>('audit_log?limit=1'))[0]?.ts)
    }catch{tell('Permission service unavailable.')}
  },[])
  useEffect(()=>{
    void load()
    const t=setInterval(load,12000)
    window.addEventListener('focus',load)
    window.addEventListener('rexy-audit',load)
    return ()=>{clearInterval(t);window.removeEventListener('focus',load);window.removeEventListener('rexy-audit',load)}
  },[load])
  return {status,latest,load,error,tell}
}

export function Connections(){
  const {status,latest}=useAccess()
  const line=(a:Key,b:Key)=>{
    if(!status)return '…'
    const links=[a,b].map(k=>status.permissions[k as Key]).filter(r=>r.mode==='connected')
    if(status.paused&&links.length)return 'Paused'
    return ['Mock','Connected · partial','Connected'][links.length]
  }
  return <>
    <div><span>Gmail</span><strong>{line('read','send')}</strong></div>
    <div><span>Calendar</span><strong>{line('calendar_read','calendar_write')}</strong></div>
    <div><span>Last audit</span><strong>{latest?fmt(latest):'None'}</strong></div>
    <button className="core-link" onClick={()=>openTool('audit')}>View audit log →</button>
  </>
}

export function Permissions({setup=false}:{setup?:boolean}={}){
  const {status:s,load,error,tell}=useAccess()
  const [busy,wait]=useState(false)
  const local=usePreferences(v=>v.localOnly)
  const {prefs,info,localInput}=useVoice()
  async function save(path:string,body:unknown,method='PUT'){
    tell('');wait(true)
    try{
      const result=await api<{remote?:string}>(path,method,body)
      if(result.remote)tell(result.remote==='unconfirmed'?'Cleared on this PC. Revoke access in your Google account as well.':'Google access cleared.')
      await load()
      window.dispatchEvent(new Event('rexy-permissions'))
      window.dispatchEvent(new Event('rexy-agenda'))
    }catch(e){tell(e instanceof Error?e.message:'Could not update access.')}
    finally{wait(false)}
  }
  if(!s)return <p>{error||'Checking permissions…'}</p>
  function revoke(){
    if(confirm('Disconnect ALL Gmail and Calendar permissions for this project and erase local tokens?'))
      void save('oauth/google/revoke',{},'POST')
  }
  function row(k:Key){
    const r=s!.permissions[k],live=r.mode==='connected',google=r.mode!=='device'
    const blocked=local||s!.paused
    return <div className="access-row" key={k}>
      <span><strong>{names[k]}</strong><small>{fmt(r.last)}</small></span>
      <b className={live?'linked':''}>{!r.enabled||live&&blocked?'Paused':live?'Connected':google?'Mock':'On request'}</b>
      {google&&<button onClick={()=>void save('permissions/'+k,{enabled:!r.enabled})}>{r.enabled?live?'Pause':'Revoke':'Enable'}</button>}
      {google&&live?<button onClick={revoke}>Revoke</button>:google?
        <button disabled={!r.enabled} onClick={()=>{
          if(!s!.configured)return tell('Mock is active. Configure Google credentials in .env and restart to connect.')
          if(blocked)return tell('Allow online access in Models and Privacy before connecting.')
          window.open(apiRoot+'oauth/google/start?scope='+k,'_blank','noopener,noreferrer')
        }}>Connect</button>:
        <button onClick={()=>{
          if(k==='microphone'){
            if(r.enabled)voice.stop('Microphone paused')
            configure({micOff:r.enabled})
          }
          void save('permissions/'+k,{enabled:!r.enabled})
        }}>{r.enabled?'Revoke':'Enable'}</button>}
    </div>
  }
  return <fieldset className="access" disabled={busy}>
    {setup&&info?.browserInput&&!info.stt&&Recognizer&&!local&&!localInput&&<label className="option-row">
      <span>Allow browser speech recognition<small>Optional when Whisper is absent. The browser vendor may receive your audio. You can change this in Voice.</small></span>
      <input type="checkbox" checked={prefs.allowBrowser} onChange={e=>preference({allowBrowser:e.target.checked})}/></label>}
    {setup&&<DeviceControls screen={s.permissions.screen.enabled}/>}
    {!setup&&<><h3><ShieldCheck/> Permission gate</h3>
    <div className="options"><label>Approval timeout<select value={s.timeout} onChange={e=>void save('settings',{key:'approval_timeout',value:+e.target.value})}>
      {[...new Set([15,30,60,90,120,180,300,s.timeout])].sort((a,b)=>a-b).map(n=><option key={n} value={n}>{n} seconds</option>)}
    </select></label></div>
    <p>New requests expire automatically. Editing keeps the original deadline.</p></>}
    {error&&<p role="status">{error}</p>}
    <h3><Mail/> Gmail</h3>{row('read')}{row('send')}
    <h3><CalendarDays/> Calendar</h3>{row('calendar_read')}{row('calendar_write')}
    {s.locked&&<button className="core-link" onClick={revoke}>Vault unavailable · Clear vault</button>}
    <p>{s.configured?'Use the same Google account for all four connections. Revoking one disconnects all four.':'No Google credentials. Mail and calendar use sample data.'}</p>
    <h3>Device access</h3>
    {row('microphone')}{row('screen')}{row('files')}
    {!setup&&<DeviceControls screen={s.permissions.screen.enabled}/>}
    <p>Revoke pauses access in Rexy. Browser permissions are managed separately in site settings.</p>
    <label className="option-row"><span><strong>Blur sensitive regions before upload</strong>
      <small>Blur the top strip. Drag over any other private areas before analysis. PII filtering can miss details.</small></span>
      <input type="checkbox" role="switch" checked={s.blur} onChange={e=>void save('settings',{key:'blur_screen',value:e.target.checked})}/></label>
  </fieldset>
}

export function Audit(){
  const [rows,set]=useState<Decision[]>()
  const [err,fail]=useState(false)
  useEffect(()=>{
    const load=()=>void api<Decision[]>('audit_log?limit=100').then(items=>{set(items);fail(false)}).catch(()=>fail(true))
    load()
    const timer=setInterval(load,7000)
    window.addEventListener('rexy-audit',load)
    return ()=>{clearInterval(timer);window.removeEventListener('rexy-audit',load)}
  },[])
  return <div className="audit-list">
    {err?<p>Couldn’t refresh audit.</p>:!rows?<p>Loading audit…</p>:!rows.length?<p>No actions recorded.</p>:null}
    {rows?.map((e,i)=><details key={e.ts+i}>
      <summary><span>{e.action.replaceAll('_',' ')}<small>{fmt(e.ts)} · {e.agent} {e.provider&&' · '+e.provider}</small></span>
        <b data-status={e.approval_status}>{e.approval_status.replaceAll('_',' ')}</b></summary>
      {e.payload_hash&&<code>#{e.approval_id} · SHA-256 {e.payload_hash}</code>}
    </details>)}
  </div>
}
