import {lazy,Suspense,useEffect,useRef,useState} from 'react'
import {ArrowRight,Check,FileAudio2,Play,ShieldCheck,Square} from 'lucide-react'
import {api} from '../lib/ws'
import {useShell} from '../stores/shell'
import {preference,useVoice,voice} from '../lib/voice'
import {read,save} from '../lib/data'
import {Permissions} from './Permissions'

const Orb=lazy(()=>import('../components/Orb'))
type Profile={name:string;version:string;private:boolean;durable:boolean}
type Review={approval_id:number;revision:number;payload_hash:string;preview:{value:string}}
const decide=(q:Review,decision:'approve'|'cancel')=>api<{approval_status:string}>('approvals/'+q.approval_id+'/decide','POST',
  {decision,expected:q.preview,revision:q.revision,payload_hash:q.payload_hash})

function Sample(){
  const {info,phase,note,prefs,engine}=useVoice()
  const [file,select]=useState<File>()
  const [status,report]=useState('')
  const [busy,wait]=useState(false)
  const cloning=info?.reference&&info.providers.includes('f5tts')
  useEffect(()=>{
    void voice.refresh()
    return ()=>{if(useVoice.getState().phase!=='idle')voice.stop('',false)}
  },[])
  return <section className="rl-sample">
    <div className="rl-line"><FileAudio2/><strong>{info?.reference?'Reference found':'Preset voice'}</strong></div>
    <code>assets/voice/reference.wav</code>
    <p>{cloning?'F5 is installed. Select the reference to try your recording.':info?.reference?'Your sample is saved. Install F5 to clone it. Until then Rexy uses a preset.':'Use a preset now or choose an authorized mono WAV, 3–30 seconds long. You can add it later in Voice.'}</p>
    {cloning&&<button className="rl-btn" onClick={()=>preference({provider:'f5tts'})}>{prefs.provider==='f5tts'?'Reference selected':'Use reference'}</button>}
    <label>Choose a recording<input type="file" accept=".wav,audio/wav" onChange={e=>{select(e.target.files?.[0]);report('')}}/></label>
    {file&&<button className="rl-btn" disabled={busy} onClick={async()=>{
      if(!confirm('Save this authorized sample as reference.wav? This replaces any previous sample.'))return
      wait(true)
      try{
        await voice.upload(file);select(undefined);report('Saved on this PC.')
        void api('permissions/files/used','POST',{}).catch(()=>{})
      }catch(e){report(e instanceof Error?e.message:'Could not save the sample.')}
      finally{wait(false)}
    }}>Approve and save WAV</button>}
    <p>“Hello, I am Rexy. I am here for you.”</p>
    <button className="rl-btn strong" disabled={busy} onClick={()=>phase==='idle'?void voice.test(true):voice.stop('',false)}>
      {phase==='idle'?<><Play/>Play preview</>:<><Square/>Stop preview</>}</button>
    <small role="status">{status} {note} {engine}</small>
  </section>
}

export function Onboarding(){
  const {name,profile}=useShell()
  const initial=Number(read('wizardStep')||0)
  const [step,go]=useState([0,1,2,3].includes(initial)?initial:0)
  const [text,change]=useState(name==='Friend'?'Sumedh Nikam':name)
  const [current,set]=useState<Profile>()
  const [review,ask]=useState<Review>()
  const held=useRef<Review>()
  const [err,show]=useState('')
  const [busy,wait]=useState(false)
  const [preset,hint]=useState(false)
  const alive=useRef(true)
  const frame=useRef<HTMLDivElement>(null)
  useEffect(()=>{
    alive.current=true
    void api<Profile>('setup/profile').then(p=>{
      if(!alive.current)return
      set(p)
      if(p.name)change(p.name)
    }).catch(()=>show('Start the server to save a name, or continue with local preferences.'))
    return ()=>{save('wizardStep','0');alive.current=false;if(held.current)void decide(held.current,'cancel').catch(()=>{})}
  },[])
  useEffect(()=>{save('wizardStep',String(step));frame.current?.scrollTo(0,0)},[step])
  function next(){
    show('')
    if(step===3){
      save('wizardStep','0')
      profile(current?.name||text.trim()||'Sumedh Nikam')
    }else go(step+1)
  }
  async function saveName(){
    const value=text.trim()
    if(!value)return show('Enter a display name.')
    if(!current||current.private||current.name===value){next();return}
    wait(true);show('')
    try{
      if(!review){
        const r=await api<Review>('setup/profile','POST',{name:value,version:current.version})
        if(!alive.current){void decide(r,'cancel').catch(()=>{});return}
        held.current=r;ask(r)
      }else{
        const result=await decide(review,'approve')
        held.current=undefined;ask(undefined)
        if(result.approval_status!=='approved')throw Error('The approval expired or the profile changed. Review it again.')
        set(await api<Profile>('setup/profile'));next()
      }
    }catch(e){
      show(e instanceof Error?e.message:'Check your server and retry.')
      if(held.current)void decide(held.current,'cancel').catch(()=>{})
      held.current=undefined;ask(undefined)
      void api<Profile>('setup/profile').then(set).catch(()=>{})
    }finally{wait(false)}
  }
  function back(){
    if(review){void decide(review,'cancel').catch(()=>{});held.current=undefined;ask(undefined)}
    else go(step-1)
    show('')
  }
  return <div className="rl-wizard">
    <div className="rl-steps" aria-label={'Step '+(step+1)+' of 4'}>{['Welcome','Profile','Voice','Permissions'].map((s,i)=>
      <span key={s} aria-current={step===i?'step':undefined} className={i<=step?'passed':''}>{i<step?<Check/>:('0'+(i+1))} {s}</span>)}</div>
    <div ref={frame} className="rl-body">
      {step===0&&<div className="rl-welcome">
        <div className="rl-orb" ref={el=>{if(el)el.inert=true}}><Suspense fallback={<span/>}><Orb state="idle" theme={document.documentElement.dataset.theme==='dark'?'dark':'light'}/></Suspense></div>
        <h2>Hello, I’m Rexy.</h2><p>Eight specialists, one conversation. Hold Space to talk or type a request. You decide which actions I can take.</p>
      </div>}
      {step===1&&<><h2>What should I call you?</h2>
        <p>Your name stays in your local profile. You can edit it later in Memory.</p>
        <label>Display name<input className="field" maxLength={60} value={text} disabled={!!review||!current||current.private||busy}
          onChange={e=>change(e.target.value)} onKeyDown={e=>{if(e.key==='Enter'&&!busy&&!review)void saveName()}}/></label>
        {current?.private&&<p>Private name protected. Open Memory to review it.</p>}
        {current&&!current.durable&&<p>PostgreSQL is unavailable. This profile is temporary.</p>}
        {review&&<p className="rl-confirm">Save <b>{review.preview.value}</b> {current?.name?'in place of '+current.name:'as your profile name'}? Choose Edit to cancel this proposal.</p>}</>}
      {step===2&&<><h2>Choose a voice</h2><Sample/></>}
      {step===3&&<><h2><ShieldCheck/>Your permissions</h2>
        <p>All device tests are optional. Mock mail and calendar work without signing in.</p>
        {preset&&<p>Using a local preset. You can upload a sample in Settings → Voice.</p>}
        <Permissions setup/></>}
      {err&&<p role="alert">{err}</p>}
    </div>
    <div className="rl-actions">
      {step>0&&<button className="rl-btn" disabled={busy} onClick={back}>{review?'Edit':'Back'}</button>}
      {step===2&&<button className="rl-btn" onClick={()=>{
        const list=useVoice.getState().info?.providers||[]
        preference({provider:list.includes('piper')?'piper':list.includes('kokoro')?'kokoro':'browser'})
        hint(true);next()
      }}>Skip sample</button>}
      <button className="rl-btn strong" disabled={busy} onClick={()=>step===1?void saveName():next()}>
        {busy?'Saving…':review?'Approve name':step===1&&current&&!current.private&&current.name!==text.trim()?'Review name':step===3?'Open workspace':'Continue'}<ArrowRight/></button>
    </div>
  </div>
}
