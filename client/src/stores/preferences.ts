import {create} from 'zustand'
import {read,save} from '../lib/data'

const defaults={micOff:false,speakFinance:true,playful:true,autoTuck:false,popTasks:true,redact:true,localOnly:false}
function load(){
  try{
    const saved=JSON.parse(read('controls')||'{}')
    return Object.fromEntries(Object.entries(defaults).map(([k,v])=>[k,typeof saved[k]==='boolean'?saved[k]:v])) as typeof defaults
  }catch{return defaults}
}
export const usePreferences=create<typeof defaults>(load)
export function configure(change:Partial<typeof defaults>){
  usePreferences.setState(change)
  save('controls',JSON.stringify(usePreferences.getState()))
}
export function mask(text:string){
  return text.replace(/[\w.+-]+@[\w.-]+\.[a-z]{2,}/gi,'[email]')
    .replace(/\b[A-Z]{5}\d{4}[A-Z]\b/gi,'[ID]')
    .replace(/(?:\+?\d[\s().-]*){9,18}\d/g,'[number]')
    .replace(/\b[\w.-]+@(?:ok\w+|ybl|paytm|upi|ibl|axl)\b/gi,'[payment ID]')
}
export const protect=(text:string)=>usePreferences.getState().redact?mask(text):text
