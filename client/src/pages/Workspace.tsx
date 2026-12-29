import {Audit} from './Permissions'
import {useEffect,useState} from 'react'
import {api} from '../lib/ws'
import {type Agenda,Schedule} from '../components/SpecialCards'
import {ChevronLeft,ChevronRight,Inbox} from 'lucide-react'
import {vault} from '../lib/data'
import {useShell,update} from '../stores/shell'

export function Daily(){
  const {day}=useShell()
  const [all,toggle]=useState(true)
  const [data,set]=useState<Agenda>()
  const [note,tell]=useState('Loading Daily Ops…')
  useEffect(()=>{
    let mounted=true
    const load=()=>void api<Agenda>('daily').then(r=>{if(mounted)set(r)}).catch(()=>{
      if(mounted){set(undefined);tell('Daily Ops unavailable. Check Personal Assistant in Models.')}
    })
    load()
    window.addEventListener('rexy-agenda',load)
    return ()=>{mounted=false;window.removeEventListener('rexy-agenda',load)}
  },[])
  if(!data)return <p>{note}</p>
  const date=new Date(Date.now()+day*86400000)
  const key=date.toLocaleDateString('sv-SE',{timeZone:'Asia/Kolkata'})
  function move(by:number){toggle(false);update({day:day+by})}
  return <>
    <div className="date-row">
      <button aria-label="Previous day" onClick={()=>move(-1)}><ChevronLeft/></button>
      <button onClick={()=>{toggle(false);update({day:0})}}>{all?'All dates':key} · Today</button>
      <button onClick={()=>toggle(true)}>All</button>
      <button aria-label="Next day" onClick={()=>move(1)}><ChevronRight/></button>
    </div>
    <Schedule data={all?data:{...data,items:data.items.filter(item=>item.start.startsWith(key))}}/>
  </>
}

export function DataVault({onDone}:{onDone:()=>void}){
  const {tab}=useShell()
  const item=vault[tab]
  return <section className="panel vault">
    <nav className="vault-tabs" aria-label="Data Vault tabs">
      {vault.map(({name},i)=><button key={name} aria-pressed={i===tab}
        aria-label={i===3?'People and meetings':name} onClick={()=>update({tab:i})}>{name}</button>)}
    </nav>
    {tab===5?<Audit/>:<><div className="table-wrap"><table aria-label={item.name+' samples'}>
      <thead><tr>{item.columns.map(c=><th key={c}>{c}</th>)}</tr></thead>
      <tbody>{item.rows.map((row,r)=><tr key={r}>{row.map((v,i)=><td key={i}
        className={tab===0&&i===2?(r?'negative':'positive'):''}>{v}</td>)}</tr>)}</tbody>
    </table>{!item.rows.length&&<div className="empty"><Inbox/>No actions recorded.</div>}</div>
    <div className="records"><span>{item.rows.length} records</span>
      <button className="link" onClick={onDone}>Done <ChevronRight size={14}/></button>
    </div></>}
  </section>
}

