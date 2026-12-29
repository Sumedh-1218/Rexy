import {create} from 'zustand'
import {read,save,vault,agents} from '../lib/data'
import {reveal} from './bot'
import {mask,usePreferences} from './preferences'
import {update} from './shell'

export const tools={briefing:'Daily Briefing',audit:'Audit log',calendar:'Daily Ops',vault:'Data Vault',log:'System Status',history:'Tasks'}
export type Tool=keyof typeof tools
type Kind=Tool|'task'
type Run='running'|'done'|'failed'
type Mode='Auto pop-up'|'Manual only'|'Off'
export type Box={x:number;y:number;w:number;h:number}
export type Pane=Box & {id:number;kind:Kind;title:string;pin:boolean;mini:boolean;closed:boolean;z:number;
  phase?:string;review?:boolean;agent:number;started:number;state:Run;summary:string;query:string;tab?:number;voice:boolean;held:boolean}
type Hint='general'|'voice'|'error'
interface Desk{
  hint:Hint|null;pinned:boolean
  active:number;lastAuto:number;locked:boolean;dock:boolean;mode:Mode;guided:boolean;panes:Pane[]
}
const locked=Number(read('lock')??-1)
const valid=Number.isInteger(locked)&&locked>=0&&locked<8
const mode=read('pilot')
export const useDesk=create<Desk>(()=>({
  hint:null,pinned:false,active:valid?locked:0,lastAuto:0,locked:valid,dock:false,panes:[],
  mode:mode==='Off'||mode==='Manual only'?mode:'Auto pop-up',guided:read('tips')==='guided'
}))
const get=useDesk.getState,set=useDesk.setState
let serial=0,layer=0,snooze=0,previous='',failures=0,ambiguous=0
export const toggleDock=(dock=!get().dock)=>set({dock})
export function selectAgent(index:number|null){
  save('lock',String(index??-1))
  set({active:index??get().lastAuto,locked:index!==null,dock:false})
}
export function pilot(mode:Mode,guided=get().guided){
  save('pilot',mode);save('tips',guided?'guided':'brief')
  if(mode!==get().mode)hideHelp(false)
  set({mode,guided})
}
const topics=[
  /\b(money|finance|financial|budget|expenses?|salary|stocks?|invest\w*|income|spend\w*|savings?|bank|cash\s?flow|loans?|bills?|tax\w*|rent|payments?|balance|transactions?|rupees?)\b|₹/i,
  /\b(doctor|medical|health\w*|workout|heart|sleep|steps|exercise|calories|diet|pulse|fitness|medicine|blood pressure)\b/i,
  /\b(personal assistant|appointments?|schedule|remind\w*|calendar|tasks?|daily ops|agenda|meetings?|timer|plan my day|alarms?)\b/i,
  /\b(people|contacts?|comms|call|send|reply|draft|e?mails?|inbox|messages?|whatsapp|sms)\b/i,
  /\b(research|papers?|scholar|study|references?|search|find|sources?|investigate|look up|compare)\b/i,
  /\b(code|coding|debug\w*|python|javascript|typescript|react|api|css|sql|function|programming|compiler|git|bugs?)\b/i,
  /\b(screen\w*|vision|image|photo|display|camera|visual|scan|ocr)\b/i,
  /\b(meta|life|journal\w*|goals?|reflection|habits?|diary|mindful\w*|meditat\w*|mood)\b/i
]
export const slugs=['finance','health','personal','comms','research','coding','vision','meta']
export function applyRoute(id:number,slug:string){
  const index=slugs.indexOf(slug)
  if(index<0)return
  if(!get().locked)set({active:index,lastAuto:index})
  patch(id,{agent:index,title:agents[index].name+' · Rexy',phase:'Planning'})
}
function intent(text:string){
  const t=text.toLowerCase()
  if(!/\b(open|show|bring up|view|display|launch|check|pull up)\b/.test(t))return
  if(/\b(task history|task tray)\b/.test(t))return {kind:'history' as const}
  const tab=vault.findIndex(v=>t.includes(v.name.toLowerCase()))
  if(/\b(vault|table|records|transactions|ledger)\b/.test(t)||tab>=0)return {kind:'vault' as const,tab:Math.max(0,tab)}
  if(/\b(agenda|schedule|calendar|daily ops|meetings?|my day)\b/.test(t))return {kind:'calendar' as const}
  if(/\b(status|diagnostics|connection)\b/.test(t))return {kind:'log' as const}
}
export function bounds(box:Box):Box{
  const w=Math.min(Math.max(278,box.w),innerWidth-20),h=Math.min(Math.max(138,box.h),innerHeight-24)
  return {w,h,x:Math.min(Math.max(10,box.x),innerWidth-w-10),y:Math.min(Math.max(10,box.y),innerHeight-h-10)}
}
export function patch(id:number,data:Partial<Pane>){
  set({panes:get().panes.map(p=>p.id===id?{...p,...data}:p)})
}
export const raise=(id:number)=>patch(id,{z:++layer,held:true})
export function dismiss(p:Pane,mini=false){
  patch(p.id,{mini,closed:!mini})
}
export function restore(p:Pane){
  if(p.tab!==undefined&&p.kind==='vault')update({tab:p.tab})
  patch(p.id,{mini:false,closed:false,held:true,z:++layer,...bounds(p)})
}
function spawn(kind:Kind,query='',voice=false){
  const {active,panes}=get()
  const left=kind==='briefing'||kind==='calendar'||kind==='vault'||kind==='history'
  const w=kind==='briefing'?390:kind==='vault'?436:kind==='calendar'?370:338
  const h={briefing:545,audit:400,task:innerHeight<=760?145:165,log:455,history:355,calendar:322,vault:388}[kind]
  const offset=panes.filter(p=>!p.closed&&!p.mini&&p.kind===kind).length%4
  const y=kind==='history'?innerHeight-Math.min(innerHeight-260,h)-86:kind==='task'?Math.min(innerHeight-h-146,(innerWidth<=900?110:88)+offset*46):112
  const box=bounds({w,h:Math.min(innerHeight-260,h),x:left?24:innerWidth-w-24-offset*20,y})
  if(kind==='task'){
    const pins=panes.filter(v=>v.pin&&!v.closed&&!v.mini)
    const corners=[box,{...box,y:innerHeight-box.h-145},{...box,x:18},{...box,x:18,y:innerHeight-box.h-145}]
    const free=corners.find(b=>b.y>=80&&pins.every(v=>b.x+b.w<=v.x||b.y+b.h<=v.y||b.x>=v.x+v.w||b.y>=v.y+v.h))
    if(free)Object.assign(box,free)
  }
  const id=++serial
  const p:Pane={...box,id,kind,title:kind==='task'?'Voice request':tools[kind],pin:false,mini:false,closed:false,z:++layer,
    agent:active,started:Date.now(),state:kind==='task'?'running':'done',summary:'',query,voice,held:false}
  if(kind==='task'){
    p.mini=!usePreferences.getState().popTasks
    if(!voice)p.title='Chat request'
  }
  const keep=panes.filter(v=>v.kind!=='task'||v.pin||(!v.mini&&!v.closed)||id-v.id<50)
  set({panes:[...keep,p],dock:false})
  return id
}
export function openTool(kind:Tool,tab?:number){
  if(tab!==undefined)update({tab})
  toggleDock(false)
  const exists=get().panes.find(p=>p.kind===kind)
  if(exists){
    patch(exists.id,{tab,agent:get().active})
    restore({...exists,tab})
  }else patch(spawn(kind),{tab})
}
export function tray(){
  const p=get().panes.find(p=>p.kind==='history'&&!p.mini&&!p.closed)
  if(p)dismiss(p)
  else openTool('history')
}
export function showHelp(hint:Hint='general',manual=false){
  const {mode,pinned}=get()
  if(mode==='Off'||!manual&&(mode!=='Auto pop-up'||pinned||Date.now()<snooze||get().hint))return
  reveal()
  set({hint,dock:false})
}
export function hideHelp(quiet=true){
  if(quiet)snooze=Date.now()+90000
  set({hint:null,pinned:false})
}
export function clearDesk(){
  previous='';failures=ambiguous=snooze=0
  set({panes:[],hint:null,pinned:false,dock:false})
}
export function redactHistory(){
  previous=mask(previous)
  set({panes:get().panes.map(p=>({...p,summary:mask(p.summary),query:mask(p.query)}))})
}
export function unclear(voice=true){
  if(++failures>=2){showHelp(voice?'voice':'error');failures=0}
}
export function startTask(text:string,voice=false){
  const action=intent(text)
  if(get().hint&&!get().pinned)hideHelp(false)
  const id=spawn('task',text,voice)
  if(action){
    openTool(action.kind,action.tab)
    const detail=action.tab===undefined?'': ' · '+vault[action.tab].name
    patch(id,{title:tools[action.kind]+detail,summary:'Opened '+tools[action.kind]+detail})
  }
  const key=text.trim().toLowerCase()
  const resolved=/\b(no (?:more )?help|thank(?:s| you) for (?:your |the )?help|not (?:confused|stuck))\b/i.test(key)
  if(resolved)ambiguous=0
  else if(/\b(confused|help|how do i|don['’]?t understand|unclear|stuck|not working|what do i do)\b/i.test(text)||/^[?.!\s]+$/.test(key))showHelp()
  else if(key===previous&&key.length<15&&key.length>0&&!action&&!topics.some(p=>p.test(key))&&!/^(hi|hello|ok|thanks|yes|no)$/i.test(key))showHelp()
  else if(/^(uh+|um+|h+m+|idk|again|what|asdf\w*|try again)\W*$/i.test(key)){
    if(++ambiguous>=2){showHelp();ambiguous=0}
  }else ambiguous=0
  previous=key
  window.setTimeout(()=>finish(id,'No response from the local socket.',true),80000)
  return id
}
export function finish(id:number,answer:string,failed=false){
  const p=get().panes.find(p=>p.id===id)
  if(!p||p.state!=='running')return
  if(failed&&answer!=='Interrupted')showHelp('error')
  else failures=0
  // Keep even an instantaneous reply visible in the task tray.
  patch(id,{state:failed?'failed':'done',summary:p.summary?p.summary+' · '+answer:answer})
  if(!failed)window.dispatchEvent(new Event('rexy-task-done'))
  if(!failed)window.setTimeout(()=>{
    const item=get().panes.find(v=>v.id===id)
    if(item&&!item.pin&&!item.held&&!item.closed)dismiss(item,true)
  },6200)
}
export function closeTop(){
  const list=get().panes.filter(v=>!v.closed&&!v.mini&&!v.pin)
  const item=list.sort((a,b)=>b.z-a.z)[0]
  if(item)dismiss(item)
  return !!item
}
