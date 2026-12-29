import {discardShot} from '../components/Findings'
import {useCallback,useEffect,useRef,useState} from 'react'
import {protect,mask,usePreferences} from '../stores/preferences'
import {finish,startTask,openTool,clearDesk,redactHistory,patch,useDesk,applyRoute,showHelp,slugs} from '../stores/desk'
import {update,useShell} from '../stores/shell'
import {resetBot} from '../stores/bot'
import {voice,useVoice,blockCloudVoice,preference} from './voice'
import {useReviews,enqueue,kill,resolved,screenQuestion,syncQueue,type RequestItem,type Decision,type Preview} from '../stores/reviews'
import type {Special} from '../components/SpecialCards'
import type {OrbState} from '../components/Orb'

export type Cashflow={type:'cashflow';source:string;period:string;income:number;expenses:number;net:number;
  categories:{name:string;amount:number}[];rows:{date:string;category:string;amount:number;balance:number}[]}
export type Message={role:'user'|'assistant'|'system';text:string;agent?:string;agents?:string[];cards?:(Cashflow|Special)[];
  sources?:Record<string,string>;tainted?:boolean;loop?:{mode:string;steps:string[]};citations?:(string|{title:string;url:string})[];retryText?:string;trace_id?:number;memory?:string[];approval_ids?:number[];storage?:string}
type Mode='online'|'local'|'offline'
type Ollama={state:string;running:boolean;models:{name:string;size:number;chat:boolean}[];
  selected:string;preference:string;source:string;recommended:string;alternatives:string[];
  hardware:{ram_gib:number|null;vram_gib:number|null;gpu:string}}
type Providers={ollama?:Ollama;checked:number;active:Mode;requested:string;keys:Record<string,boolean>;provider_status:Record<string,string>;online:string[];offline:string[];
  available:string[];disabled_agents:string[];free_accounts:string[];local_only:boolean;forced:boolean;vision_local:boolean;
  used:number|null;cap:number;rpm:number;last_provider:string;reason:string}
type Services={postgres:string;redis:string}
type Turn={id:number;spoken:boolean;text:string}
const initial:Services={postgres:'unavailable',redis:'unavailable'}
const host='127.0.0.1:8765'
export async function api<T>(path:string,method='GET',body?:unknown,signal?:AbortSignal):Promise<T>{
  const res=await fetch('http://'+host+'/api/'+path,{method,cache:'no-store',
    signal,headers:method==='GET'?{}:{'X-Rexy':'core','Content-Type':body instanceof Blob?body.type:'application/json'},
    body:body instanceof Blob?body:JSON.stringify(body)})
  const result=await res.json()
  if(!res.ok)throw Error(typeof result.detail==='string'?result.detail:'Could not complete the request.')
  return result
}
export function useCore(){
  const socket=useRef<WebSocket|null>(null)
  const turn=useRef<Turn|null>(null)
  const [connected,setConnected]=useState(false)
  const [active,setActive]=useState<Mode>('local')
  const [providers,setProviders]=useState<Providers>()
  const [services,setServices]=useState(initial)
  const [messages,setMessages]=useState<Message[]>([])
  const [stream,setStream]=useState('')
  const [lastPong,setPong]=useState('Waiting')
  const [reported,setReported]=useState<OrbState>('idle')
  const localOnly=usePreferences(s=>s.localOnly)
  const [clearId,markClear]=useState(0)
  function resetChat(resume:boolean){
    voice.forgetReplay()
    voice.stop('',!resume)
    socket.current?.readyState===WebSocket.OPEN&&socket.current.send('{"type":"new_conversation"}')
    setMessages([]);setStream('');markClear(n=>n+1)
    if(resume)voice.resumeWake()
  }
  function newChat(){resetChat(true)}
  function clearSession(){resetChat(false);clearDesk()}
  function redact(){
    redactHistory()
    setStream(s=>mask(s))
    setMessages(ms=>ms.map(m=>({...m,text:mask(m.text)})))
  }
  const append=useCallback((msg:Message)=>setMessages(prev=>[...prev.slice(-79),msg]),[])
  const stop=useCallback((reason:string)=>{
    if(!turn.current)return
    finish(turn.current.id,reason,true)
    turn.current=null
    setStream('');update({preview:'idle'})
  },[])
  const syncReviews=useCallback(async()=>{
    try{syncQueue(await api<RequestItem[]>('approvals'))}catch{useReviews.setState({error:'Reconnect before reviewing.'})}
  },[])
  async function decide(item:RequestItem,decision:string,edited?:Preview){
    const id=item.approval_id
    if(useReviews.getState().busy)return
    const body={type:'approval',approval_id:id,decision,edited,revision:item.revision,payload_hash:item.payload_hash}
    useReviews.setState({busy:id,error:''})
    const ws=socket.current
    if(ws?.readyState===WebSocket.OPEN){
      ws.send(JSON.stringify(body))
      setTimeout(()=>{if(useReviews.getState().busy===id)void syncReviews()},18000)
      return
    }
    try{
      const e=await api<Decision>('approvals/'+id+'/decide','POST',body)
      resolved(e)
      if(e.output)append({role:'assistant',text:e.output,agent:e.agent})
    }catch(e){useReviews.setState({busy:0,error:e instanceof Error?e.message:'Decision unavailable.'})}
  }
  useEffect(()=>{
    function halt(){
      voice.stop('Stopped',false)
      stop('Interrupted')
      update({preview:'idle',panel:null})
      if(socket.current?.readyState===WebSocket.OPEN)socket.current.send(JSON.stringify({type:'interrupt',cancel_pending:true}))
      else for(const r of useReviews.getState().queue){
        void api<Decision>('approvals/'+r.approval_id+'/decide','POST',{decision:'cancel'}).then(resolved).catch(()=>void syncReviews())
      }
      voice.resumeWake()
    }
    const refreshDevices=()=>void api<{permissions:{microphone:{enabled:boolean}}}>('permissions').then(s=>{
      if(!s.permissions.microphone.enabled){
        usePreferences.setState({micOff:true})
        if(useVoice.getState().wake)voice.stop('Microphone paused')
      }else usePreferences.setState({micOff:false})
    }).catch(()=>{})
    refreshDevices()
    window.addEventListener('focus',refreshDevices)
    function mic(){void api('permissions/microphone/used','POST',{}).catch(()=>{})}
    window.addEventListener('rexy-microphone',mic)
    window.addEventListener('rexy-stop',halt)
    return ()=>{window.removeEventListener('focus',refreshDevices);window.removeEventListener('rexy-microphone',mic);window.removeEventListener('rexy-stop',halt)}
  },[stop,syncReviews])
  const begin=useCallback((ws:WebSocket,text:string,spoken:boolean,meta?:{observation?:object;wake_state?:string})=>{
    stop('Interrupted')
    const id=startTask(text,spoken)
    const {active,locked}=useDesk.getState()
    turn.current={id,spoken,text}
    ws.send(JSON.stringify({type:'user_message',mode:spoken?'voice':'text',text,request_id:id,
      observation:meta?.observation,wake_state:meta?.wake_state,decider:useVoice.getState().prefs.decider,
      local_only:usePreferences.getState().localOnly,agent:locked?slugs[active]:undefined}))
    if(!spoken)append({role:'user',text})
  },[append,stop])
  useEffect(()=>{
    let stopped=false,retry=0,timer=0,pong=0
    const controller=new AbortController()
    let current:Mode|undefined,notice=0,seq=0
    let unavailable=false
    function network(){
      blockCloudVoice(current==='offline'||navigator.onLine===false||current==='local'&&unavailable)
    }
    function reflect(mode:Mode){
      setActive(mode)
      if(current&&mode!==current){
        clearTimeout(notice)
        const announce=()=>{
          if(stopped)return
          if(turn.current||useVoice.getState().phase!=='idle'||useReviews.getState().busy){notice=window.setTimeout(announce,500);return}
          if(!document.hidden)void voice.play('Switching to '+(mode==='online'?'online':'local')+' mode, Rexy is ready.',true)
        }
        notice=window.setTimeout(announce,400)
      }
      current=mode;network()
    }
    async function refresh(){
      const n=++seq
      try{
        const res=await fetch('http://'+host+'/health/providers',{signal:controller.signal})
        if(!res.ok)throw Error()
        const body=await res.json()
        if(!stopped&&n===seq){
          unavailable=Object.values(body.provider_status||body.keys||{}).some(v=>v==='Unreachable'||v==='Retry next check')
          reflect(body.active);setProviders(body);setServices(body.services||initial)
        }
      }catch{if(!stopped&&n===seq)setServices(initial)}
    }
    function connect(){
      const ws=new WebSocket('ws://'+host+'/ws?user_id=1')
      socket.current=ws
      ws.onopen=()=>{
        if(stopped)return
        setConnected(true)
        ws.send(JSON.stringify({type:"watch_actions"}))
        if(usePreferences.getState().localOnly)void api('settings','PUT',{key:'local_only',value:true}).then(refresh).catch(()=>{})
        voice.append=append
        voice.connect(data=>{
          if(ws.readyState!==WebSocket.OPEN)return false
          const m=data as {type:string;text:string;observation?:object;wake_state?:string}
          if(m.type==='interrupt'||m.type==='voice_preview')stop('Interrupted')
          if(m.type==='user_message')begin(ws,m.text,true,m)
          else if(m.type==='transcript'){
            const {active,locked}=useDesk.getState()
            ws.send(JSON.stringify({...m,agent:locked?slugs[active]:undefined}))
          }else ws.send(JSON.stringify(data))
          return true
        })
        const ping=()=>{
          if(ws.readyState!==WebSocket.OPEN)return
          ws.send('{"type":"ping"}')
          pong=window.setTimeout(()=>ws.close(),4500)
          void refresh()
        }
        ping();timer=window.setInterval(ping,6000)
      }
      ws.onmessage=event=>{
        if(stopped)return
        let m
        try{m=JSON.parse(event.data)}catch{return}
        if(!m)return
        const job=turn.current
        if(m.type==='stopped'){
          voice.stop('Stopped',false);stop('Interrupted');discardShot()
          update({panel:null,preview:'idle'});voice.resumeWake();return
        }
        if(m.type==='pending'){syncQueue(m.items);return}
        if(m.type==='approval_request'){enqueue(m,m.request_id);return}
        if(m.type==='audit'){resolved(m.entry);return}
        if(m.action_result){append({role:'assistant',agent:m.agent,text:protect(m.text)});return}
        if(m.type==='error'&&m.code==='review_failed'){
          useReviews.setState({busy:0,error:m.message})
          if(/expired|changed|resolved/.test(m.message))void syncReviews()
          return
        }
        if(m.type==='error'&&m.recoverable){showHelp('error');return}
        if(m.request_id!=null&&m.request_id!==job?.id)return
        if(m.type==='instant'){
          if(m.command==='briefing')openTool('briefing')
          if(m.command==='calendar')openTool('calendar')
          if(m.command==='vault'||m.command==='finance')openTool('vault',0)
          return
        }
        voice.receive(m)
        if(m.type==='pong'){clearTimeout(pong);setPong(new Date().toLocaleTimeString())}
        if(m.type==='mode_changed'){reflect(m.mode);void refresh()}
        if(m.type==='state')setReported(m.orb)
        if(!job||m.request_id!==job.id)return
        const id=job.id
        if(m.type==='state'){
          update({preview:m.orb})
          patch(id,{phase:m.orb==='routing'?'Routing':m.orb==='permission_gate'?'Review':'Thinking'})
        }
        if(m.type==='routing')applyRoute(id,m.selected[0])
        if(m.type==='step')patch(id,{phase:m.step==='tool'?'Reading · '+String(m.tool).replace(/_/g,' '):m.step==='dispatch'?'Working':m.step==='compose'?'Composing':'Saving'})
        if(m.type==='token'){
          setStream(s=>s+m.text)
          patch(id,{phase:'Responding'})
        }
        if(m.type==='message'&&m.final){
          const text=protect(m.text)
          append({...m,text,role:'assistant',retryText:m.retry?job.text:undefined})
          if(m.instant==='repeat')window.setTimeout(()=>voice.repeat(),0)
          if(m.clarify)showHelp()
          patch(id,{review:!!m.approval_ids?.some((n:number)=>!useReviews.getState().done[n])})
          finish(id,text)
          setStream('');turn.current=null
          if(!job.spoken){
            update({preview:'idle'})
            if(m.cards?.some((c:{type:string})=>c.type==='cashflow')&&usePreferences.getState().speakFinance&&
                typeof AudioContext!=='undefined'&&useVoice.getState().phase==='idle')void voice.play(text)
          }
          if(m.agent==='vision'&&m.cards?.some((c:{type:string})=>c.type==='vision')){
            screenQuestion(useDesk.getState().panes.find(x=>x.id===id)?.query||'Describe this screen')
            update({panel:'screen'})
          }
        }
        if(m.type==='error'){
          stop(m.message)
          if(job.spoken)voice.stop(m.message,false)
          append({role:'system',text:m.message})
        }
      }
      ws.onclose=()=>{
        clearInterval(timer);clearTimeout(pong)
        if(stopped)return
        stop('Disconnected before reply.')
        voice.disconnect()
        useReviews.setState({busy:0})
        setConnected(false);setServices(initial);retry=window.setTimeout(connect,2500)
      }
    }
    connect()
    window.addEventListener('offline',network)
    window.addEventListener('online',network)
    window.addEventListener('rexy-models',refresh)
    return ()=>{stopped=true;window.removeEventListener('offline',network);window.removeEventListener('online',network);clearTimeout(notice);window.removeEventListener('rexy-models',refresh);clearTimeout(retry);clearTimeout(pong);clearInterval(timer);socket.current?.close()}
  },[append,begin,stop,syncReviews])
  function emergency(){
    const ws=socket.current
    if(ws?.readyState!==WebSocket.OPEN){
      kill()
      finish(startTask('Stop'),'Stopped locally.')
      return
    }
    voice.stop('Stopped',false)
    stop('Interrupted')
    discardShot()
    update({panel:null,preview:'idle'})
    begin(ws,'Stop',false)
    voice.resumeWake()
  }
  useEffect(()=>{
    function control(event:Event){
      const command=(event as CustomEvent).detail
      if(command==='reset')resetBot()
      if(command==='new')newChat()
      if(command==='mute'||command==='unmute'){
        preference({muted:command==='mute'})
        if(command==='mute'){voice.stop('Voice muted',false);voice.resumeWake()}
      }
      if(['dark','light','auto'].includes(command))useShell.getState().setTheme(command)
    }
    const retry=(e:Event)=>echo((e as CustomEvent).detail)
    window.addEventListener('rexy-control',control)
    window.addEventListener('rexy-voice-stop',emergency)
    window.addEventListener('rexy-retry',retry)
    return ()=>{
      window.removeEventListener('rexy-control',control)
      window.removeEventListener('rexy-voice-stop',emergency)
      window.removeEventListener('rexy-retry',retry)
    }
  },[begin,append])
  function echo(input:string){
    if(/^(?:(?:hey\s+)?(?:rexy|raxy|rexi|reksy)[,\s]+)?(?:stop|abort|cancel)[.!\s]*$/i.test(input.trim())){emergency();return true}
    const text=protect(input)
    const ws=socket.current
    if(ws?.readyState!==WebSocket.OPEN){
      finish(startTask(text),'Server disconnected. Message was not sent.',true)
      append({role:'system',text:'Start the local server and try again. Your text was not sent.'})
      return false
    }
    if(useVoice.getState().phase!=='idle')voice.stop('',false)
    begin(ws,text,false)
    return true
  }
  const signal=useCallback((orb:OrbState)=>{
    if(socket.current?.readyState===WebSocket.OPEN)socket.current.send(JSON.stringify({type:'state',orb}))
  },[])
  return {append,syncReviews,decide,messages,stream:protect(stream),echo,signal,reported,services,lastPong,connected,clearId,clearSession,newChat,redact,
    providers,mode:connected?(localOnly?'offline':active):'offline'}
}
export type Core=ReturnType<typeof useCore>
