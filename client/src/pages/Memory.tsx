import {useCallback,useEffect,useState} from 'react'
import {Download,RefreshCw} from 'lucide-react'
import {api,type Core} from '../lib/ws'

type Fact={id:number;key:string;value:string;sensitive:boolean;updated_at:string}
type Pending={id:number;action_json:{kind:string;preview:{key?:string;value?:string;body?:string;title?:string}}}
type Viewer={facts:Fact[];pending:Pending[];storage:string;use_sensitive:boolean;encoder:string}
const display=(value:string)=>value.replace(/_/g,' ')
const describe=(error:unknown)=>error instanceof Error?error.message:'Server unavailable.'
export function Memory({core}:{core:Core}){
  const [data,set]=useState<Viewer>()
  const [edit,select]=useState<number>()
  const [draft,write]=useState('')
  const [confirm,ask]=useState('')
  const [privateEdit,approve]=useState(false)
  const [busy,wait]=useState(false)
  const [note,say]=useState('')
  const [error,fail]=useState('')
  const reload=useCallback(async()=>{
    try{set(await api<Viewer>('memory'));fail('')}
    catch(e){fail(describe(e))}
  },[])
  useEffect(()=>{void reload()},[reload,core.messages.length])
  useEffect(()=>{
    if(!data?.pending.length)return
    const timer=setInterval(()=>void reload(),30000)
    return ()=>clearInterval(timer)
  },[data?.pending.length,reload])
  function reset(){
    select(undefined);ask('');approve(false);write('')
  }
  async function change(path:string,method:string,body:unknown,result:string){
    wait(true);say('');fail('')
    try{
      await api(path,method,body)
      if(path==='memory'&&method==='DELETE')core.clearSession()
      reset();await reload();say(result)
    }catch(e){fail(describe(e))}
    finally{wait(false)}
  }
  async function download(){
    wait(true)
    try{
      const saved=await api('memory/export')
      const blob=new Blob([JSON.stringify(saved,null,2)],{type:'application/json'})
      const link=document.createElement('a')
      link.href=URL.createObjectURL(blob);link.download='rexy-memory.json'
      link.click();setTimeout(()=>URL.revokeObjectURL(link.href),2000)
      say('Export requested. Keep this file private.')
    }catch(e){fail(describe(e))}
    finally{wait(false)}
  }
  return <fieldset className="memory" disabled={busy}>
    <div className="mem-line"><h3>Memory</h3>
      <button onClick={()=>void reload()}><RefreshCw size={13}/> Refresh</button></div>
    {error&&<p role="alert">{error}</p>}
    {note&&<p role="status">{note}</p>}
    {!data&&!error&&<p>Connecting to local storage…</p>}
    {data&&<>
      <p>{data.storage==='postgres'?'PostgreSQL · '+data.encoder:'Temporary session only. Reconnect PostgreSQL for saved data.'}</p>
      <label className="option-row"><span><strong>Use confirmed private facts in replies</strong>
        <small>Saved private facts stay visible here when recall is off.</small></span>
        <input type="checkbox" role="switch" checked={data.use_sensitive} onChange={e=>void change('settings','PUT',
          {key:'use_sensitive',value:e.target.checked},'Recall updated.')}/></label>
      {!!data.pending.length&&<p>Review pending changes in the permission dialog. Unapproved changes expire automatically.</p>}
      <h3>Profile facts · {data.facts.length}</h3>
      {!data.facts.length&&<p>Try “My dining cap is 5000 per month” in chat.</p>}
      {data.facts.map(f=><div className="mem-row" key={f.id}>
        <strong>{display(f.key)}{f.sensitive?' · Private':''}</strong>
        {edit===f.id?<form onSubmit={e=>{
          e.preventDefault()
          void change('memory/'+f.id,'PATCH',{value:draft,confirm:privateEdit},'Fact updated.')
        }}>
          <input aria-label="Fact value" className="field" required maxLength={300} value={draft}
            onChange={e=>{write(e.target.value);approve(false)}}/>
          <label><input type="checkbox" checked={privateEdit} onChange={e=>approve(e.target.checked)}/> Confirm if private</label>
          <div className="mem-line"><button type="button" onClick={reset}>Cancel</button>
            <button disabled={!draft.trim()||f.sensitive&&!privateEdit}>Save</button></div>
        </form>:<>
          <p>{String(f.value)}</p>
          {confirm===String(f.id)?<div className="mem-line"><button onClick={reset}>Cancel</button>
            <button onClick={()=>void change('memory/'+f.id,'DELETE',undefined,'Fact deleted.')}>Confirm delete</button></div>:
            <div className="mem-line"><small>{new Date(f.updated_at).toLocaleDateString()}</small>
              <button onClick={()=>{reset();select(f.id);write(String(f.value))}}>Edit</button>
              <button onClick={()=>{reset();ask(String(f.id))}}>Delete</button></div>}
        </>}
      </div>)}
      <p>Editing or deleting a fact also removes linked saved turns. Open chat and task windows keep their current text until cleared.</p>
      <div className="mem-line"><button onClick={()=>void download()}><Download size={14}/> Export JSON</button>
        <button disabled={data.storage!=='postgres'} onClick={()=>{reset();ask('clear')}}>Clear memory</button></div>
      <p>Exports include private facts, summaries and chat history from the current store.</p>
      {confirm==='clear'&&<div className="mem-row">
        <p>Erase profile facts, summaries, conversations, linked traces, pending requests and this tab’s tasks? Data Vault rows, voice files and the audit log will stay.</p>
        <div className="mem-line"><button onClick={reset}>Cancel</button>
          <button onClick={()=>void change('memory','DELETE',{confirm:'CLEAR'},'Memory cleared.')}>Erase saved memory</button></div></div>}
    </>}
  </fieldset>
}
