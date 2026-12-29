import {useEffect,useRef,useState} from 'react'
import {Bell,Mic,Monitor} from 'lucide-react'
import {api} from '../lib/ws'
import {read,save} from '../lib/data'
import {voice} from '../lib/voice'
import {usePreferences} from '../stores/preferences'

export const privacyHelp='Use the site controls beside the address bar to allow the microphone, then reload. In Windows Settings → Privacy & security → Microphone, enable access for desktop apps.'
export type Probe={grant:string;level:number;device:string;running:boolean}
export async function micPermission(){
  try{return (await navigator.permissions.query({name:'microphone' as PermissionName})).state}
  catch{return 'unknown'}
}
export function Microphone({onResult}:{onResult?:(p:Probe)=>void}){
  const [result,set]=useState<Probe>({grant:'',level:0,device:'',running:false})
  const [volume,level]=useState(0)
  const end=useRef<()=>void>(()=>{})
  const blocked=usePreferences(p=>p.micOff)
  useEffect(()=>{
    const stop=()=>end.current()
    const hide=()=>{if(document.hidden)stop()}
    window.addEventListener('rexy-stop',stop)
    document.addEventListener('visibilitychange',hide)
    return ()=>{stop();window.removeEventListener('rexy-stop',stop);document.removeEventListener('visibilitychange',hide)}
  },[])
  useEffect(()=>{if(blocked)end.current()},[blocked])
  async function test(){
    end.current()
    voice.stop('',false)
    let stream:MediaStream|undefined,ctx:AudioContext|undefined,frame=0,timer=0,done=false,peak=0
    let device=''
    function finish(grant='granted'){
      if(done)return
      done=true;clearTimeout(timer);cancelAnimationFrame(frame)
      stream?.getTracks().forEach(t=>t.stop())
      void ctx?.close().catch(()=>{})
      const final={grant,device,level:peak,running:false}
      set(final);level(peak);onResult?.(final)
      voice.resumeWake()
    }
    end.current=()=>finish(device?'granted':'cancelled')
    level(0);set({grant:'',device:'',level:0,running:true})
    try{
      ctx=new AudioContext()
      const resume=ctx.resume().catch(()=>{})
      stream=await navigator.mediaDevices.getUserMedia({audio:true})
      if(done){stream.getTracks().forEach(t=>t.stop());return}
      const track=stream.getAudioTracks()[0]
      device=track.label||'Default input'
      track.onended=()=>finish('lost')
      window.dispatchEvent(new Event('rexy-microphone'))
      set({grant:'granted',device,level:0,running:true})
      const analyser=ctx.createAnalyser()
      ctx.createMediaStreamSource(stream).connect(analyser)
      analyser.fftSize=1024
      const buffer=new Float32Array(analyser.fftSize)
      const tick=()=>{
        analyser.getFloatTimeDomainData(buffer)
        let power=0
        for(const n of buffer)power+=n*n
        const v=Math.min(1,Math.sqrt(power/buffer.length)*6)
        peak=Math.max(peak,v);level(v)
        frame=requestAnimationFrame(tick)
      }
      timer=window.setTimeout(()=>finish(),5000)
      await resume
      if(!done)tick()
    }catch(e){finish(e instanceof DOMException&&e.name==='NotAllowedError'?'denied':'unavailable')}
  }
  return <div className="device-test">
    <div className="rl-line"><button className="rl-btn" disabled={blocked} onClick={()=>result.running?end.current():void test()}>
      <Mic/>{result.running?'Finish test':'Speak to test'}</button>
      <meter min="0" max="1" low={.05} optimum={.5} value={volume} aria-label="Input volume"/></div>
    <small role="status">{blocked?'Enable Microphone in Permissions.':result.running?result.device||'Waiting for microphone access…':
      result.grant==='granted'?result.device+(result.level>=.05?' · Signal detected':' · Silent. Check mute and Windows input volume.'):
      result.grant?privacyHelp:'Five seconds of local input. No audio is uploaded.'}</small>
  </div>
}

export function notify(message:string){
  if(read('alerts')!=='on'||!('Notification' in window)||Notification.permission!=='granted')return
  try{
    const n=new Notification('Rexy',{body:message,tag:'rexy-alert'})
    n.onclick=()=>{window.focus();n.close()}
    save('lastAlert',new Date().toISOString())
    void api('permissions/notifications/used','POST',{}).catch(()=>{})
  }catch{/* Browser can block desktop delivery even after a grant. */}
}
export function DeviceControls({screen}:{screen:boolean}){
  const [alerts,set]=useState(()=>read('alerts')==='on'&&'Notification' in window&&Notification.permission==='granted')
  const [help,note]=useState('')
  const [capture,report]=useState('')
  async function toggle(){
    if(alerts){save('alerts','off');set(false);note('Rexy alerts paused. Revoke the browser grant in site settings.');return}
    try{
      if(!('Notification' in window)||await Notification.requestPermission()!=='granted')throw Error()
      save('alerts','on');set(true);note('Task and daily briefing alerts enabled.')
      notify('Notifications are ready.')
    }catch{note('Alerts are off. Check Notifications in browser site settings.')}
  }
  async function testScreen(){
    try{
      const s=await navigator.mediaDevices.getDisplayMedia({video:true,audio:false})
      s.getTracks().forEach(t=>t.stop())
      report('Sharing works. Test stopped without capturing an image.')
      await api('permissions/screen/used','POST',{}).catch(()=>{})
    }catch{report('Sharing cancelled or blocked. Use the Screen button and paste a screenshot instead.')}
  }
  const last=read('lastAlert')
  return <>
    <Microphone/>
    <div className="rl-line"><button className="rl-btn" disabled={!screen||!navigator.mediaDevices?.getDisplayMedia} onClick={()=>void testScreen()}><Monitor/>Test sharing</button>
      <span>Ctrl+Shift+S or paste an image</span></div>
    {capture&&<small role="status">{capture}</small>}
    <div className="rl-line"><button className="rl-btn" onClick={()=>void toggle()}><Bell/>{alerts?'Revoke alerts':'Allow alerts'}</button>
      <small>{last?'Last alert · '+new Date(last).toLocaleString():'Optional task and briefing alerts'}</small></div>
    {help&&<small role="status">{help}</small>}
    <small>Files are selected through a picker. Only choose items you want to import. Rexy cannot browse your folders.</small>
    <details><summary>Windows microphone help</summary><p>{privacyHelp}</p></details>
  </>
}
