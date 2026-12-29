import {create} from 'zustand'
import {read,save,themes,type Theme} from '../lib/data'
import type {OrbState} from '../components/Orb'

export type Panel='settings'|'welcome'|'palette'|'agent'|'screen'|'approvals'|'log'|'vault'|'calendar'|'notices'|null
interface Shell {
  diagnosticsPage?:boolean;memoryPage?:boolean; voicePage?:boolean;theme:Theme; name:string; tab:number; panel:Panel; chat:boolean
  preview:OrbState; selected:number; day:number; onboarded:boolean
  show:(panel:Panel)=>void
  setTheme:(theme:Theme)=>void
  profile:(name:string)=>void
}
const stored=read('theme') as Theme
export const useShell=create<Shell>(set=>({
  theme:themes.includes(stored)?stored:'auto', name:read('name')||'Sumedh Nikam', onboarded:read('wizardV1')==='done',
  tab:0, day:0, panel:read('wizardV1')==='done'?null:'welcome', chat:false, preview:'idle', selected:0,
  show:panel=>set({panel}),
  setTheme:theme=>{save('theme',theme);set({theme})},
  profile:name=>{save('name',name);save('wizardV1','done');set({name,onboarded:true,panel:null})}
}))
export const update=useShell.setState
export function cycleTheme(){
  const {theme,setTheme}=useShell.getState()
  setTheme(themes[(themes.indexOf(theme)+1)%3])
}
