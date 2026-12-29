import {useState} from 'react'
import {Check,Clipboard,Clock3,Mail,ShieldCheck,ScanLine} from 'lucide-react'
import {protect} from '../stores/preferences'
import {useReviews} from '../stores/reviews'
import {Findings,type Reading} from './Findings'
import {update} from '../stores/shell'
import {openTool} from '../stores/desk'

type MailCard={type:'email';provider:string;summary:string;approval:number;to:string[];subject:string;body:string}
type Gate={type:'review';approval:number;kind:string;preview:{cmd?:string;title?:string;start_iso?:string;when_iso?:string}}
export type Agenda={type:'calendar';items:{title:string;start:string;end:string}[];source:string;
  tasks:{title:string;status:string}[];taskSource:string;proposed?:{title:string;start_iso:string;end_iso:string}}
export type Special=Reading|MailCard|Gate|Agenda|{type:'vision'}|{type:'metrics';source:string;items:{date:string;sleep:number|null;steps:number|null}[]}|
  {type:'code';code:string;language:string}|{type:'inbox';source:string;items:{id:string;sender:string;subject:string;urgent:boolean}[]}
const when=(value:string)=>new Date(value).toLocaleString('en-IN',{dateStyle:'medium',timeStyle:'short',timeZone:'Asia/Kolkata'})+' IST'
function Decision({card}:{card:MailCard|Gate}){
  const mail=card.type==='email'
  const item=useReviews(s=>s.queue.find(v=>v.approval_id===card.approval))
  const done=useReviews(s=>s.done[card.approval])
  return <section className="special-card decision">
    <h4>{mail?<Mail/>:<ShieldCheck/>}{mail?'Email draft · '+card.provider:card.kind.replaceAll('_',' ')}</h4>
    {mail?<><strong>{protect(card.subject)}</strong><p>{protect(card.summary)}</p></>:<strong>{card.preview.cmd||card.preview.title}</strong>}
    <small>{item?'Awaiting review':done?.output||'Review closed'}</small>
    <button onClick={()=>openTool('vault',5)}>View audit</button>
  </section>
}

function Code({text,language}:{text:string;language:string}){
  const [status,set]=useState('Copy')
  const chunks=text.split(/(#[^\n]*|"[^"\n]*"|'[^'\n]*'|\b(?:for|def|of|const|let|return|import|in|range|function|print|yield|if|else|while|class|from|sum)\b|\b\d+\b)/g)
  return <section className="special-card snippet">
    <h4>{language}<button onClick={async()=>{
      try{await navigator.clipboard.writeText(text);set('Copied')}catch{set('Select text to copy')}
    }}>{status==='Copied'?<Check/>:<Clipboard/>}{status}</button></h4>
    <pre><code>{chunks.map((s,i)=>i%2?<span key={i} className={/^\d/.test(s)?'digits':/^['"#]/.test(s)?'literal':'keyword'}>{s}</span>:s)}</code></pre>
  </section>
}

export function Schedule({data,compact=false}:{data:Agenda;compact?:boolean}){
  return <section className="special-card agenda-card">
    <h4><Clock3/>Daily Ops</h4>
    {data.proposed&&<div className="proposal"><strong>{data.proposed.title} · proposed</strong><p>{when(data.proposed.start_iso)}</p></div>}
    <small>{data.source}</small>
    {!data.items.length&&<p>No meetings for this date.</p>}
    {data.items.slice(0,compact?4:30).map((row,i)=><div key={i} className="day-item">
      <b>{protect(row.title)}</b><span>{when(row.start)}</span></div>)}
    <small>Tasks · {data.taskSource}</small>
    {data.tasks.map((row,i)=><div className="day-item" key={i}>{row.title}<span>{row.status}</span></div>)}
    {compact&&<button onClick={()=>openTool('calendar')}>Open Daily Ops</button>}
  </section>
}

export function SpecialCard({card}:{card:Special}){
  switch(card.type){
    case 'email':case 'review':return <Decision card={card}/>
    case 'code':return <Code text={card.code} language={card.language}/>
    case 'calendar':return <Schedule compact data={card}/>
    case 'perception':return <Findings data={card}/>
    case 'vision':return <section className="special-card"><h4><ScanLine/>One-frame review</h4>
      <button onClick={()=>update({panel:'screen'})}>Choose a window…</button></section>
    case 'inbox':return <section className="special-card"><h4><Mail/>{card.source} inbox</h4>
      {card.items.map(m=><div key={m.id}>{m.id} · {protect(m.sender)}{m.urgent?' · Urgent':''}<br/><b>{protect(m.subject)}</b></div>)}</section>
    case 'metrics':return <section className="special-card"><h4>Wellness log</h4><small>{card.source}</small>
      <table><thead><tr><th>Day</th><th>Sleep</th><th>Steps</th></tr></thead>
        <tbody>{card.items.map((row,i)=><tr key={i}><td>{row.date}</td>
          <td>{row.sleep==null?'—':row.sleep+' h'}</td><td>{row.steps?.toLocaleString('en-IN')??'—'}</td></tr>)}</tbody></table></section>
  }
}
