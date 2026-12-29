import {useEffect,useRef,useState} from 'react'
import {ScanLine,Upload} from 'lucide-react'
import {api,type Core} from '../lib/ws'
import {blur,draw,grid,sample} from '../lib/frame'
import {applyRoute,bounds,finish,patch,startTask,useDesk} from '../stores/desk'
import {update} from '../stores/shell'
import {protect,usePreferences} from '../stores/preferences'
import {screenQuestion,useReviews} from '../stores/reviews'
import {discardShot,showShot,type Reading} from '../components/Findings'
import type {Status} from './Permissions'

type Desktop=Window & {__TAURI_INTERNALS__?:{invoke:(cmd:string)=>Promise<string>}}
export function Screen({core}:{core:Core}){
  const canvas=useRef<HTMLCanvasElement>(null)
  const [status,set]=useState<Status>()
  const [ready,show]=useState(false)
  const [demo,example]=useState(false)
  const [remote,allow]=useState(false)
  const [busy,wait]=useState(false)
  const [note,tell]=useState('')
  const [q,ask]=useState(useReviews.getState().question||'What should I check in this window?')
  const request=useRef<AbortController>()
  const share=useRef<MediaStream>()
  const task=useRef(0)
  const timer=useRef(0)
  const drag=useRef<{x:number;y:number}>()
  const locked=useDesk(s=>s.locked&&s.active!==6)
  const canShare=!usePreferences(s=>s.localOnly)&&core.mode==='online'&&!!core.providers?.available.some(p=>p!=='groq')
  const enabled=status?.permissions.screen.enabled&&!locked&&!core.providers?.disabled_agents.includes('vision')
  const files=enabled&&status?.permissions.files.enabled
  function cleanup(){
    clearTimeout(timer.current)
    request.current?.abort()
    share.current?.getTracks().forEach(t=>t.stop())
    const c=canvas.current
    if(c)c.width=c.height=0
    if(task.current){finish(task.current,'Review closed.');task.current=0}
  }
  function reset(){cleanup();allow(false);show(false);wait(false);tell('')}
  useEffect(()=>{
    void api<Status>('permissions').then(set).catch(()=>tell('Check the permission service.'))
    discardShot()
    return ()=>{cleanup();screenQuestion('')}
  },[])
  useEffect(()=>{
    function paste(e:ClipboardEvent){
      const file=e.clipboardData?.files[0]
      if(file&&files&&!busy){e.preventDefault();void prepare(file)}
    }
    window.addEventListener('paste',paste)
    return ()=>window.removeEventListener('paste',paste)
  })
  async function prepare(input:File|'demo'|'capture'){
    if(!enabled||busy)return
    reset();wait(true)
    const c=canvas.current!
    const signal=(request.current=new AbortController()).signal
    const isDemo=input==='demo'
    let capture:MediaStream|undefined
    try{
      if(isDemo)sample(c)
      else if(input==='capture'){
        let native=''
        const tauri=(window as Desktop).__TAURI_INTERNALS__
        if(tauri)native=await tauri.invoke('capture_screen_once').catch(()=>'')
        if(signal.aborted)return
        if(native.startsWith('data:image/png;base64,')){
          const img=new Image();img.src=native;await img.decode()
          if(signal.aborted)return
          draw(c,img,img.naturalWidth,img.naturalHeight)
        }else{
          if(!navigator.mediaDevices?.getDisplayMedia)throw Error('Screen sharing unavailable. Paste a screenshot or use the sample.')
          capture=await navigator.mediaDevices.getDisplayMedia({video:true,audio:false})
          if(signal.aborted)return
          share.current=capture
          const video=document.createElement('video')
          video.muted=true;video.srcObject=capture
          await video.play()
          if(signal.aborted)return
          draw(c,video,video.videoWidth,video.videoHeight)
          video.srcObject=null
        }
      }else{
        if(!files||!['image/png','image/jpeg','image/webp'].includes(input.type)||input.size>12000000)
          throw Error('Choose a PNG, JPEG or WebP file under 12 MB with Files enabled.')
        const img=await createImageBitmap(input)
        try{if(!signal.aborted)draw(c,img,img.width,img.height)}finally{img.close()}
      }
      if(signal.aborted)return
      if(status?.blur&&!isDemo)blur(c,0,0,c.width,c.height*.12)
      example(isDemo);show(true)
      timer.current=window.setTimeout(()=>{reset();tell('Unused frame discarded.')},90000)
    }catch(e){
      if(!signal.aborted)tell(e instanceof DOMException?'Sharing cancelled or unavailable. Paste, drop or pick an image, or try the sample.':e instanceof Error?e.message:'Capture unavailable.')
    }finally{
      capture?.getTracks().forEach(t=>t.stop())
      if(!signal.aborted)wait(false)
    }
  }
  async function analyze(){
    const c=canvas.current!
    const signal=request.current!.signal
    const id=task.current=startTask('One-frame screen review')
    applyRoute(id,'vision')
    patch(id,{phase:'Reading frame'})
    wait(true);tell('')
    const cloud=remote&&canShare&&!demo
    allow(false)
    try{
      const body={image:c.toDataURL('image/png'),grid:grid(c),sample:demo,question:protect(q),remote:cloud,consent:cloud?'once':''}
      const thumb=document.createElement('canvas')
      draw(thumb,c,Math.min(c.width,460),Math.max(1,Math.round(c.height*Math.min(1,460/c.width))))
      const preview=thumb.toDataURL('image/jpeg',.78)
      thumb.width=thumb.height=c.width=c.height=0
      show(false)
      const reply=await api<Reading>('vision','POST',body,signal)
      if(signal.aborted)return
      const data={...reply,text:protect(reply.text),findings:reply.findings.map(protect),task:id}
      showShot(data,preview)
      core.append({role:'assistant',agent:'vision',text:data.text,cards:[data]})
      finish(id,'Screen review complete · '+data.source)
      const pane=useDesk.getState().panes.find(p=>p.id===id)
      if(pane)patch(id,{...bounds({...pane,h:385}),held:true})
      task.current=0
      update({panel:null,chat:true})
    }catch(e){
      if(!signal.aborted){tell(e instanceof Error?e.message:'Review stopped.');finish(id,'Screen review stopped.',true);task.current=0}
    }finally{if(!signal.aborted)wait(false)}
  }
  const point=(e:React.PointerEvent<HTMLCanvasElement>)=>{
    const c=e.currentTarget,r=c.getBoundingClientRect()
    return {x:(e.clientX-r.left)*c.width/r.width,y:(e.clientY-r.top)*c.height/r.height}
  }
  return <div className="special-card capture" onDragOver={e=>e.preventDefault()} onDrop={e=>{
    e.preventDefault();if(files&&e.dataTransfer.files[0])void prepare(e.dataTransfer.files[0])
  }}>
    <h4><ScanLine/> One frame · private by default</h4>
    <p>Sharing stops after one frame. Check the preview before analysis. Only a small preview stays in this tab for 45 seconds.</p>
    {core.providers?.disabled_agents.includes('vision')&&<p>Enable Screen/Vision in Settings → Models.</p>}
    {locked&&<p>Choose Auto or Screen/Vision first.</p>}
    {status&&!status.permissions.screen.enabled&&<p>Enable Screen in Settings → Permissions.</p>}
    <input className="field" aria-label="Screen question" value={q} maxLength={500} onChange={e=>ask(e.target.value)}/>
    <canvas ref={canvas} hidden={!ready} aria-label="Frame to analyze" onPointerDown={e=>{
      drag.current=point(e);e.currentTarget.setPointerCapture(e.pointerId)
    }} onPointerUp={e=>{
      const from=drag.current,to=point(e)
      if(from)blur(e.currentTarget,Math.min(from.x,to.x),Math.min(from.y,to.y),Math.abs(from.x-to.x),Math.abs(from.y-to.y))
      drag.current=undefined
    }}/>
    {ready?<><small>{demo?'Generated sample · no screen access. ':''}Drag a rectangle to blur private areas. Redaction may miss text.</small>
      {canShare&&!demo&&<label><input type="checkbox" checked={remote} onChange={e=>allow(e.target.checked)}/> Allow this image and question to go to configured cloud vision providers once. Providers may retain data.</label>}
      <div className="action-row"><button disabled={busy||!enabled} onClick={()=>void analyze()}>{demo?'Analyze sample':remote&&canShare?'Analyze with cloud access':'Analyze locally'}</button>
        <button onClick={reset}>Discard</button></div></>:
      busy?<button onClick={reset}>Cancel review</button>:<>
        <div className="action-row">
          <button disabled={!enabled} onClick={()=>void prepare('capture')}>Share one frame</button>
          {files&&<label className="csv-button"><Upload/> Choose image<input type="file" accept="image/png,image/jpeg,image/webp" onChange={e=>{
            const f=e.target.files?.[0];if(f)void prepare(f);e.target.value=''
          }}/></label>}
          <button disabled={!enabled} onClick={()=>void prepare('demo')}>Use current screen preview · mock</button>
        </div>
        <small>{files?'Drop an image here or paste with Ctrl+V.':'File input requires Files access.'}</small></>}
    {note&&<p role="status">{note}</p>}
  </div>
}
