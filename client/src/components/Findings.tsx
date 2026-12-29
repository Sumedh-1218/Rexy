import {ScanLine} from 'lucide-react'
import {create} from 'zustand'
import {useState} from 'react'
import {openTool} from '../stores/desk'

export type Region={x:number;y:number;w:number;h:number;label:string}
export type Reading={type:'perception';task:number;source:string;confidence:string;text:string;
  regions:Region[];findings:string[];table?:string}
const useShot=create<{task:number;url:string;reading?:Reading}>(()=>({task:0,url:''}))
export const discardShot=()=>useShot.setState({task:0,url:'',reading:undefined})
export function showShot(reading:Reading,url:string){
  useShot.setState({task:reading.task,url,reading})
  setTimeout(()=>{if(useShot.getState().task===reading.task)discardShot()},45000)
}
export function TaskShot({id}:{id:number}){
  const data=useShot(s=>s.task===id?s.reading:undefined)
  return data?<Findings data={data} compact/>:null
}
export function Findings({data,compact=false}:{data:Reading;compact?:boolean}){
  const src=useShot(s=>s.task===data.task?s.url:'')
  const [note,tell]=useState('')
  const error=data.regions.find(r=>r.label.includes('#')||r.label.includes('division'))
  return <section className="special-card findings">
    <h4><ScanLine/> Screen review <small>{data.source} · {data.confidence}</small></h4>
    {src?<div className="screen-shot">
      <img src={src} alt="Temporary frame with highlighted findings"/>
      {data.regions.map((r,i)=><i key={i} title={r.label} style={{left:r.x*100+'%',top:r.y*100+'%',width:r.w*100+'%',height:r.h*100+'%'}}><b>{i+1}</b></i>)}
    </div>:<small>Preview discarded</small>}
    {data.table&&<strong>{data.table}</strong>}
    {data.regions.map((r,i)=><small key={i}>{i+1} · {r.label}</small>)}
    <ul>{data.findings.map((s,i)=><li key={i}>{s}</li>)}</ul>
    {!compact&&<div className="action-row">
      <button onClick={()=>tell(error?data.findings.find(f=>f.includes('=IF(')||f.includes(error.label))||'Check the referenced cells and data types.':
        'Select the formula cell, check its referenced range and share a new crop with the formula bar visible. No cells were changed.')}>Fix formula</button>
      <button onClick={()=>tell([data.table||'No reliable grid count.',data.text].join(' · '))}>Summarize table</button>
      <button onClick={()=>openTool('vault',0)}>Open Finance</button>
      {src&&<button onClick={discardShot}>Discard preview</button>}
    </div>}
    {note&&<p role="status">{note}</p>}
  </section>
}
