import type {CSSProperties} from 'react'
import {ChevronRight,Network} from 'lucide-react'
import {agents} from '../lib/data'

interface AgentRailProps {
  agents: {name:string;status:'idle'|'active'|'thinking'|'awaiting'|'offline'}[]
  activeIds:string[]
  onSelect:(name:string)=>void
}
export function AgentRail({agents:items,onSelect,activeIds}:AgentRailProps){
  return <aside className="panel rail" aria-label="Agents">
    <div className="head"><Network/><h2>Agents</h2><span className="counter">{items.length}</span></div>
    <div className="agent-list">{items.map(({name,status},index)=>{
      const {icon:Icon,color}=agents[index]
      return <button key={name} className={'agent '+(activeIds.includes(name)?'on':'')}
        style={{'--tint':color} as CSSProperties} onClick={()=>onSelect(name)}>
        <span className="tile"><Icon size={19}/></span>
        <span className="agent-label">{name}<small><i className="status-dot"/>{status}</small></span>
        <ChevronRight size={14} className="chevron"/>
      </button>
    })}</div>
  </aside>
}
