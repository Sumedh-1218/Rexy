import {create} from 'zustand'
import {read,save} from '../lib/data'

export type Edge='left'|'right'|'top'|'bottom'
export type Point={x:number;y:number}
type Place={home:Point|null;edge:Edge|null;t:number}
const initial:Place={home:null,edge:null,t:.5}
function load():Place{
  try{
    const p=JSON.parse(read('bot')||'null')
    if(!p||!(p.t>=0&&p.t<=1)||!['left','right','top','bottom',null].includes(p.edge))return initial
    if(p.home&&![p.home.x,p.home.y].every(n=>Number.isFinite(n)&&n>=0&&n<=1))return initial
    return p
  }catch{return initial}
}
export const useBot=create(()=>({place:load(),temporary:false}))
export function place(change:Partial<Place>,temporary=false){
  const next={...useBot.getState().place,...change}
  useBot.setState({place:next,temporary})
  if(!temporary)save('bot',JSON.stringify(next))
}
export const resetBot=()=>place(initial)
export const reveal=()=>{if(useBot.getState().place.edge)place({edge:null})}
