import {useEffect,useRef,useState} from 'react'
import {LockKeyhole,ShieldCheck,Square} from 'lucide-react'
import {kill,useReviews,type RequestItem,type Preview} from '../stores/reviews'
import type {Core} from '../lib/ws'

const labels:Record<string,string>={send_email:'Send email',calendar_create:'Create event',calendar_update:'Update event',
  calendar_delete:'Delete event',sandbox_exec:'Run reviewed local demo',profile_write:'Confirm profile change',ui_change:'Change Rexy settings',journal_write:'Save note',
  to:'To',start_iso:'Starts · IST',end_iso:'Ends · IST',when_iso:'Reminder · IST',cmd:'Command',cwd:'Working folder'}
const title=(key:string)=>labels[key]||key.replaceAll('_',' ').replace(/^./,s=>s.toUpperCase())

function Editor({item,core}:{item:RequestItem;core:Core}){
  const {queue,busy,error}=useReviews()
  const {action,until,timeout_sec:seconds}=item
  const {kind,preview,provider,editable}=action
  const [edit,change]=useState(false)
  const [draft,write]=useState<Preview>(preview)
  const [clock,tick]=useState(Date.now())
  const left=Math.max(0,Math.ceil((until-clock)/1000))
  useEffect(()=>{
    const timer=setInterval(()=>tick(Date.now()),200)
    return ()=>clearInterval(timer)
  },[])
  useEffect(()=>{
    if(!left&&!busy)void core.syncReviews()
  },[left,busy,core.syncReviews])
  const live=provider==='connected'
  const calendar=kind.startsWith('calendar_')
  function submit(choice:string){
    const fields=Object.fromEntries(editable.map(k=>{
      let value=draft[k]
      if(Array.isArray(preview[k])&&typeof value==='string')value=value.split(',').map(v=>v.trim()).filter(Boolean)
      return [k,value]
    }))
    void core.decide(item,choice,choice==='edit'?fields:undefined)
  }
  return <>
    <header className="gate-head">
      <div className="review-clock" style={{background:'conic-gradient(#ffad31 '+100*left/seconds+'%,var(--edge) 0)'}}>
        <span>{left}s</span>
      </div>
      <div><small><LockKeyhole size={13}/> Permission required · {queue.length} pending</small>
        <h2 id="review-title">{title(kind)}</h2></div>
      <strong className={live?'real':''}>{live?'LIVE · Google':provider==='mock'?'Mock':'Local'}</strong>
    </header>
    <div className="gate-fields">
      {item.revision>1&&!edit&&<p className="revision">Updated preview · Review the changes before approving.</p>}
      {Object.entries(preview).map(([key,value])=>{
        const time=key.endsWith('_iso')
        const text=Array.isArray(draft[key])?(draft[key] as string[]).join(', '):String(draft[key])
        const input={className:'field','aria-label':title(key),value:time?text.slice(0,16):text,
          onChange:(e:React.ChangeEvent<HTMLInputElement|HTMLTextAreaElement>)=>write({...draft,[key]:e.target.value+(time?':00+05:30':'')})}
        return <label key={key}><strong>{title(key)}</strong>
          {edit&&editable.includes(key)?key==='body'?<textarea {...input} rows={6} maxLength={3000}/>:
            <input {...input} type={time?'datetime-local':'text'} placeholder={Array.isArray(value)?'Comma-separated email addresses':''}/>:
            <span>{time?String(value).replace('T',' ').slice(0,16):Array.isArray(value)?value.join(', ')||(key==='to'?'Edit to add a recipient':'None'):String(value)||'None'}</span>}
        </label>
      })}
    </div>
    <div className="gate-foot">
      <p>{live?(calendar?'Google Calendar will change. Guests may receive email updates.':'Approval sends this message through Gmail.'):
        provider==='mock'?'Simulation only. No email or invitations will leave this PC.':'This change applies on this device.'}</p>
      {action.conflict&&!edit&&<p role="alert">Time conflict. Edit the time before approval.</p>}
      {error&&<p role="alert">{error}</p>}
      <div className="gate-buttons">
        <button onClick={()=>kill()} title="Stop all and cancel every pending request"><Square size={12}/> Stop all</button>
        <button disabled={!!busy} onClick={()=>edit?(change(false),write(preview)):submit('cancel')}>{edit?'Discard edits':'Cancel'}</button>
        {!edit&&kind==='send_email'&&<button disabled={!!busy} onClick={()=>submit('reject')}>Reject</button>}
        {!!editable.length&&!edit&&<button disabled={!!busy||!left} onClick={()=>change(true)}>Edit</button>}
        <button className="grant" disabled={!!busy||!left||!edit&&(action.conflict||kind==='send_email'&&!preview.to?.toString())}
          onClick={e=>e.detail<=1&&submit(edit?'edit':'approve')}><ShieldCheck size={16}/>{!left?'Expired':busy?'Working…':edit?'Review changes':live?'Approve live':'Approve'}</button>
      </div>
    </div>
  </>
}

export function PermissionGate({core}:{core:Core}){
  const item=useReviews(s=>s.queue[0])
  const ref=useRef<HTMLDialogElement>(null)
  useEffect(()=>{
    if(!item)return
    let keys=''
    function type(e:KeyboardEvent){
      if(e.ctrlKey||e.metaKey||e.altKey||e.isComposing||(e.target as HTMLElement).closest('input,textarea,select'))return
      if(e.key===' '&&keys.startsWith('rexy'))e.preventDefault()
      if(e.key.length===1)keys=(keys+e.key.toLowerCase()).slice(-20)
      if(/rexy[, ]+stop$/.test(keys)){e.preventDefault();keys='';kill()}
    }
    window.addEventListener('keydown',type)
    return ()=>window.removeEventListener('keydown',type)
  },[!!item])
  useEffect(()=>{
    if(!item)return
    const node=ref.current!
    node.showModal()
    return ()=>node.close()
  },[!!item])
  if(!item)return null
  return <dialog className="pop gate" aria-labelledby="review-title" ref={ref} onCancel={e=>{e.preventDefault();kill()}}>
    <Editor key={item.approval_id+'-'+item.revision} core={core} item={item}/>
  </dialog>
}
