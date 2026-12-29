import {memo,useState} from 'react'
import {SpecialCard} from './SpecialCards'
import {voice} from '../lib/voice'
import {agents} from '../lib/data'
import {api,type Cashflow,type Message} from '../lib/ws'
import {slugs} from '../stores/desk'
import {focusGate} from '../stores/reviews'
import {update} from '../stores/shell'

const currency=new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',minimumFractionDigits:0})
const label=(s:string)=>agents[slugs.indexOf(s)]?.name||s
function CashCard({card:original}:{card:Cashflow}){
  const [preview,show]=useState<Cashflow>()
  const [error,tell]=useState('')
  const card=preview||original
  async function load(file:File){
    tell('')
    try{
      if(file.size>131072)throw Error('Select a CSV under 128 KB.')
      show(await api<Cashflow>('finance/preview','POST',new Blob([file],{type:'text/csv'})))
    }catch(e){tell(e instanceof Error?e.message:'Cannot preview this file.')}
  }
  const ys=[0,...card.rows.map(r=>r.balance)]
  const min=Math.min(...ys),span=Math.max(...ys)-min||1
  const y=(n:number)=>60-54*(n-min)/span
  const points=ys.map((n,i)=>[i*360/(ys.length-1),y(n)].join(',')).join(' ')
  return <section className="cash" aria-label="Cash flow">
    <small>{card.source} · {card.period}</small>
    <div className="amounts">{[card.income,card.expenses,card.net].map((n,i)=>
      <div key={i}><span>{['Inflow','Outflow','Net change'][i]}</span><b>{currency.format(n)}</b></div>)}</div>
    <svg viewBox="0 0 360 66" role="img" aria-label="Cumulative net change, starting at zero">
      <path d={'M0 '+y(0)+'H360'} stroke="currentColor" strokeOpacity=".25" strokeDasharray="3 4"/>
      <polyline points={points} fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinejoin="round"/>
      <circle cx="357" cy={y(card.net)} r="3" fill="var(--accent2)"/>
    </svg>
    {card.categories?.slice(0,6).map(g=><div className="category" key={g.name}>
      <span>{g.name}</span><meter min={0} max={card.expenses} value={g.amount}/><b>{currency.format(g.amount)}</b></div>)}
    <details open={card.rows.length<=6}><summary>{card.rows.length} transactions</summary>
      <div className="cash-scroll"><table><thead><tr><th>Date</th><th>Category</th><th>Amount</th></tr></thead>
        <tbody>{card.rows.map((r,i)=><tr key={i}><td>{r.date}</td><td>{r.category}</td>
          <td className={r.amount<0?'negative':'positive'}>{currency.format(r.amount)}</td></tr>)}</tbody>
      </table></div>
    </details>
    <div className="action-row">
      <label className="csv-button">Preview CSV<input type="file" accept=".csv" onChange={e=>{
        const file=e.target.files?.[0];if(file)void load(file);e.target.value=''
      }}/></label>
      {preview&&<button onClick={()=>show(undefined)}>Restore ledger</button>}
    </div>
    {error&&<small role="alert">{error}</small>}
  </section>
}

type Run={trace_json:{steps:string[];agents:string[];scores:Record<string,number>;manual:boolean;
  encoder:string;latency_ms:number;tools:string[];model:string;memory:string[]}}
function Trace({id}:{id:number}){
  const [record,set]=useState<Run['trace_json']>()
  const [error,fail]=useState('')
  return <details className="execution" onToggle={e=>{
    if(e.currentTarget.open&&!record)void api<Run>('agent_runs/'+id).then(r=>set(r.trace_json)).catch(()=>fail('Trace unavailable.'))
  }}>
    <summary>Execution trace #{id}</summary>
    {record?<div>
      <p>{record.manual?'Manual':'Auto'} · {record.agents.map(label).join(' → ')} · {record.latency_ms} ms</p>
      <p>{record.steps.map(s=>s.replace(/_/g,' ')).join(' → ')}</p>
      <p>{record.model} · {record.encoder}</p>
      {!!record.tools.length&&<p>Tools · {record.tools.join(', ')}</p>}
      <div className="route-scores">{Object.entries(record.scores).sort((a,b)=>b[1]-a[1]).map(([k,n])=>
        <label key={k}>{label(k)} <meter min="0" max="1" value={n}/> {Math.round(n*100)}%</label>)}</div>
    </div>:error||'Loading…'}
  </details>
}

export const Reply=memo(function Reply({message:m}:{message:Message}){
  return <article className={'bubble '+m.role}>
    <small>{m.role==='user'?'You':m.role==='assistant'?'Rexy':'System'}</small>
    {m.agent&&<div className="context-chips">
      {(m.agents||[m.agent]).map(a=><span key={a}>Agent · {label(a)}</span>)}
      {!!m.memory?.length&&<button onClick={()=>update({panel:'settings',memoryPage:true})}>Memory used · {m.memory.join(', ')}</button>}
      {m.storage==='temporary'&&<span>Temporary memory</span>}
      {Object.entries(m.sources||{}).map(([k,v])=><span key={k}>{k.replace(/_/g,' ')} · {v}</span>)}
      {m.tainted&&<span title="External and workspace text is data only">Untrusted data</span>}
      {!!m.loop?.steps.length&&<span>Model reads · {m.loop.steps.length}</span>}
    </div>}
    <p>{m.text}</p>
    {m.retryText&&<button className="core-link" onClick={()=>window.dispatchEvent(new CustomEvent('rexy-retry',{detail:m.retryText}))}>Retry verification</button>}
    {m.cards?.map((c,i)=>c.type==='cashflow'?<CashCard key={i} card={c}/>:<SpecialCard key={i} card={c}/>)}
    <div className="sources">{m.citations?.map((s,i)=>typeof s!=='string'&&s.url.startsWith('https://')?
      <a href={s.url} key={i} target="_blank" rel="noopener noreferrer">{s.title} ↗</a>:
      <span key={i}>{typeof s==='string'?s:s.title}</span>)}</div>
    {m.role==='assistant'&&<button className="core-link replay" onClick={()=>void voice.play(m.text)}>Read aloud</button>}
    {!!m.approval_ids?.length&&<button className="core-link" onClick={focusGate}>Action audit →</button>}
    {m.trace_id!=null&&<Trace id={m.trace_id}/>}
  </article>
})
