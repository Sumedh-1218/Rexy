import {useState} from 'react'
import {agents} from '../lib/data'
import {slugs,useDesk} from '../stores/desk'
import {update} from '../stores/shell'
import {api,type Core} from '../lib/ws'

const examples=['What is cashflow and how do I control it?','Show my sleep and steps',
  'Schedule dentist next Tuesday 4pm','Draft a reply to email 1','Research React state with sources',
  'Show Python list comprehension code','Look at my screen','What is my name?']
export function Models({core}:{core:Core}){
  const [note,tell]=useState('')
  const [busy,wait]=useState(false)
  const p=core.providers
  const {locked,active}=useDesk()
  async function save(key:string,value:unknown){
    wait(true);tell('')
    try{
      await api('settings','PUT',{key,value})
      window.dispatchEvent(new Event('rexy-models'))
    }catch(e){tell(e instanceof Error?e.message:'Could not update settings.')}
    finally{wait(false)}
  }
  if(!p)return <p>Start the local server to manage models.</p>
  const switchItem=(k:string,list:string[],name:string)=>void save(k,list.includes(name)?list.filter(s=>s!==name):[...list,name])
  return <fieldset className="memory models" disabled={busy}>
    <h3>Model router · {core.mode.toUpperCase()}</h3>
    <div className="choices">{['auto','online','offline'].map(m=><button key={m} aria-pressed={p.requested===m}
      onClick={()=>void save('mode',m)}>{m}</button>)}</div>
    <p>{p.local_only?'Local-only overrides online requests.':p.requested==='offline'?'External model traffic is off.':
      p.online.length===0?'Online needs a key in .env. Restart Rexy after adding one.':'Only eligible providers are tried, in the order below.'}</p>
    {Object.entries(p.provider_status||p.keys).map(([k,value])=><div className="model-line" key={k}><b>{k}</b><span>{value}</span></div>)}
    {['gemini','groq'].filter(k=>p.online.includes(k)).map(k=><label key={k} className="option-row"><span>I confirm my {k} key is on a free account</span>
      <input type="checkbox" role="switch" checked={p.free_accounts.includes(k)} onChange={()=>switchItem('free_accounts',p.free_accounts,k)}/></label>)}
    <p>Account billing cannot be checked here. Use free-tier keys only. The router sends public guide excerpts for Finance and Research. Screen sharing needs separate approval.</p>
    <div className="model-line"><b>Ollama</b><span>{p.offline.includes('ollama')?'Chat ready':'Rules fallback'}{p.vision_local?' · Vision ready':''}</span></div>
    <p>{p.used??'—'} / {p.cap} daily tokens · {p.rpm} calls/min per agent<br/>Last model request · {p.last_provider}</p>
    {p.reason&&<p>{p.reason}</p>}
    {note&&<p role="alert">{note}</p>}
    <h3>Specialists</h3>
    <p>Test starts a sample chat. {locked?'Your manual lock is active. Choose Auto to test other agents.':'No real account changes are made.'}</p>
    {agents.map(({icon:Icon,name},i)=>{
      const disabled=p.disabled_agents.includes(slugs[i])
      return <div className="model-line" key={name}>
        <Icon size={16}/><b>{name}</b>
        <button disabled={disabled||locked&&active!==i||!core.connected} onClick={()=>{
          update({panel:null,chat:true});core.echo(examples[i])
        }}>Test</button>
        <label className="option-row"><input type="checkbox" role="switch" checked={!disabled} aria-label={'Enable '+name}
          onChange={()=>switchItem('disabled_agents',p.disabled_agents,slugs[i])}/></label>
      </div>
    })}
  </fieldset>
}
