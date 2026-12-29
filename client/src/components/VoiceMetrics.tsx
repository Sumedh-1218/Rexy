import {useEffect,useState} from 'react'
import {api} from '../lib/ws'

type Metrics={audio_drops:number;stats:Record<string,{p50:number|null;p95:number|null;n:number}>}
const labels={first_token:'First token',first_audio:'First audio',stt_endpoint:'STT endpoint',barge_in:'Barge-in'}
export function VoiceMetrics(){
  const [data,set]=useState<Metrics>()
  useEffect(()=>{
    const c=new AbortController()
    const read=()=>void api<Metrics>('metrics/recent?limit=50','GET',undefined,c.signal).then(set).catch(()=>set(undefined))
    read()
    const timer=window.setInterval(read,4000)
    return ()=>{clearInterval(timer);c.abort()}
  },[])
  return <section aria-label="Voice diagnostics" style={{paddingBlock:12}}>
    <div className="model-line"><b>Voice · ms</b><span>p50 / p95</span></div>
    {Object.entries(labels).map(([k,title])=>{
      const s=data?.stats[k]
      return <div className="model-line" key={k}>{title}<strong>{s?.n?s.p50+' / '+s.p95:'—'}</strong></div>
    })}
    <div className="model-line">Audio gaps<strong>{data?.audio_drops??'—'}</strong></div>
  </section>
}
