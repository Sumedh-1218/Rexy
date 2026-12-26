import {CalendarDays,Database,ChevronLeft,ChevronRight,Maximize2,Inbox} from 'lucide-react'
import {schedule,vault} from '../lib/data'
import {useShell,update} from '../stores/shell'
import {Button} from '../components/ui/button'

export function Daily({expanded=false}:{expanded?:boolean}){
  const {day,show}=useShell()
  const date=new Date()
  date.setDate(date.getDate()+day)
  return <section className="panel daily">
    <div className="head"><CalendarDays/><h2>Daily Ops</h2><span className="sample">Sample</span>
      {!expanded&&<Button variant="icon" aria-label="Expand schedule" onClick={()=>show('calendar')}><Maximize2/></Button>}
    </div>
    <div className="date-row">
      <button onClick={()=>update({day:0})} title="Jump to today">
        {day===0?'Today · ':''}{date.toLocaleDateString('en-US',{weekday:'short',month:'short',day:'numeric'})}
      </button>
      <div className="flex">
        <button aria-label="Previous day" onClick={()=>update({day:day-1})}><ChevronLeft/></button>
        <button aria-label="Next day" onClick={()=>update({day:day+1})}><ChevronRight/></button>
      </div>
    </div>
    {day===0?<div className="agenda">{schedule.map(([time,title,duration,color])=>
      <div className="appointment" key={time}><time>{time}</time><i style={{background:color}}/>
        <strong>{title}</strong><small>{duration}</small></div>)}</div>:
      <div className="empty"><CalendarDays/>No sample events on this day.<button className="link" onClick={()=>update({day:0})}>Today</button></div>}
  </section>
}

export function DataVault({expanded=false}:{expanded?:boolean}){
  const {tab,show}=useShell()
  const item=vault[tab]
  return <section className="panel vault">
    <div className="head"><Database/><h2>Data Vault</h2><span className="sample">Sample</span>
      {!expanded&&<Button variant="icon" aria-label="Expand vault" onClick={()=>show('vault')}><Maximize2/></Button>}
    </div>
    <nav className="vault-tabs" aria-label="Sample data">
      {vault.map(({name},i)=><button key={name} aria-pressed={i===tab}
        aria-label={i===3?'People and meetings':name} onClick={()=>update({tab:i})}>{name}</button>)}
    </nav>
    <div className="table-wrap"><table aria-label={item.name+' samples'}>
      <thead><tr>{item.columns.map(c=><th key={c}>{c}</th>)}</tr></thead>
      <tbody>{item.rows.map((row,r)=><tr key={r}>{row.map((v,i)=><td key={i}
        className={tab===0&&i===2?(r?'negative':'positive'):''}>{v}</td>)}</tr>)}</tbody>
    </table>{!item.rows.length&&<div className="empty"><Inbox/>No actions recorded.</div>}</div>
    <div className="records"><span>{item.rows.length} records</span>
      <button className="link" onClick={()=>expanded?show(null):show('vault')}>{expanded?'Done':'View table'} <ChevronRight size={14}/></button>
    </div>
  </section>
}

export function Workspace(){
  return <aside className="workspace" aria-label="Workspace"><Daily/><DataVault/></aside>
}
