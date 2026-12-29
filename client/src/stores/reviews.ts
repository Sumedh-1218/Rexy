import {create} from 'zustand'
import {applyRoute,finish,openTool,patch,startTask} from './desk'
import {update} from './shell'

export type Preview=Record<string,string|string[]|number|boolean>
export type Action={kind:string;preview:Preview;provider:string;editable:string[];conflict:boolean}
export type RequestItem={approval_id:number;revision:number;payload_hash:string;timeout_sec:number;remaining_ms:number;
  action:Action;action_json?:Action;agent:string;until:number}
export type Decision={approval_id:number;agent:string;action:string;provider:string;approval_status:string;
  output:string;request?:RequestItem;ts:string;payload_hash:string}
type Store={queue:RequestItem[];done:Record<number,Decision>;busy:number;error:string;question:string}
export const useReviews=create<Store>(()=>({queue:[],done:{},busy:0,error:'',question:''}))
const get=useReviews.getState,set=useReviews.setState
const tasks=new Map<number,number>()
export function enqueue(item:RequestItem,task?:number){
  const id=item.approval_id
  const existing=get().queue.find(r=>r.approval_id===id)
  if(get().done[id]||existing&&existing.revision>item.revision)return
  if(task)tasks.set(id,task)
  const until=Math.min(existing?.until??Infinity,Date.now()+item.remaining_ms)
  const next={...item,action:item.action??item.action_json!,until}
  set({queue:existing?get().queue.map(r=>r===existing?next:r):[...get().queue,next],busy:get().busy===id?0:get().busy,error:''})
}
export function syncQueue(items:RequestItem[]){
  set({queue:get().queue.filter(r=>items.some(i=>i.approval_id===r.approval_id)),busy:0})
  items.forEach(item=>enqueue(item))
}
export function resolved(entry:Decision){
  const id=entry.approval_id
  window.dispatchEvent(new Event('rexy-audit'))
  if(entry.approval_status==='pending'){
    if(entry.request)enqueue(entry.request)
    return
  }
  if(get().done[id])return
  const known=get().queue.find(q=>q.approval_id===id)
  set({queue:get().queue.filter(q=>q.approval_id!==id),done:{...get().done,[id]:entry},busy:0,error:''})
  const old=tasks.get(id)
  tasks.delete(id)
  if(old&&!Array.from(tasks.values()).includes(old))patch(old,{review:false})
  if(!known)return
  const ok=entry.approval_status==='approved'
  if(ok&&known.action.kind==='ui_change'){
    window.dispatchEvent(new CustomEvent('rexy-control',{detail:known.action.preview.command}))
  }
  const result=startTask(entry.action.replaceAll('_',' ')+' · '+entry.provider)
  applyRoute(result,entry.agent)
  finish(result,entry.output||entry.approval_status,['failed','unknown'].includes(entry.approval_status))
  if(ok&&/^(calendar_|todo_|reminder_)/.test(entry.action)){
    openTool('calendar')
    window.dispatchEvent(new Event('rexy-agenda'))
  }
}
export function focusGate(){
  if(!get().queue.length){update({panel:null});openTool('vault',5)}
}
export function kill(){
  window.dispatchEvent(new Event('rexy-stop'))
}
export function screenQuestion(text:string){
  set({question:text})
}
