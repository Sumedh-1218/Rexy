import {useEffect,useRef,useState} from 'react'
import {ArrowUp,CalendarDays,Database,Activity,Radio,MessagesSquare,ChevronUp} from 'lucide-react'
import {useShell,update} from '../stores/shell'
import type {Core} from '../lib/ws'
import {Button} from './ui/button'

export function ChatStream({core}:{core:Core}){
  const {chat,show}=useShell()
  const [input,setInput]=useState('')
  const list=useRef<HTMLDivElement>(null)
  const box=useRef<HTMLInputElement>(null)
  useEffect(()=>{
    if(chat&&list.current)list.current.scrollTop=list.current.scrollHeight
  },[core.messages,chat])
  const latest=core.messages[core.messages.length-1]
  return <section className={'chat '+(chat?'full':'')} aria-label="Chat">
    {chat?<div className="messages" ref={list} role="log">
      <div className="response">
        <h3><Radio/> Rexy <span className="sample">Local diagnostics</span></h3>
        <p>Send a line to test the connection. The server echoes your words back here.</p>
        <div className="service-grid">
          {Object.entries({WebSocket:core.connected?'ok':'offline',PostgreSQL:core.services.postgres,Redis:core.services.redis}).map(([k,v])=>
            <div key={k}><span>{k}</span><b>{v}</b></div>)}
        </div>
        <details><summary>Connection details</summary>Last pong · {core.lastPong}<br/>Orb reported by server · {core.reported}</details>
      </div>
      {core.messages.map((m,i)=><article key={i} className={'bubble '+m.role}>
        <small>{m.role==='assistant'?'Rexy · Echo':m.role==='user'?'You':'System'}</small>
        <p>{m.text}</p></article>)}
    </div>:latest&&<button className="peek" onClick={()=>update({chat:true})}><MessagesSquare size={15}/>
      <span>{latest.role==='assistant'?'Echo · ':''}{latest.text}</span><ChevronUp size={15}/></button>}
    <div className="chips">
      <button onClick={()=>show('calendar')}><CalendarDays/>My day</button>
      <button onClick={()=>show('vault')}><Database/>Data Vault</button>
      <button onClick={()=>show('log')}><Activity/>System status</button>
    </div>
    <form className="entry" onSubmit={e=>{
      e.preventDefault()
      if(input.trim()){if(core.echo(input.trim()))setInput('');update({chat:true});box.current?.focus()}
    }}>
      <MessagesSquare size={18}/>
      <input ref={box} aria-label="Echo message" value={input} maxLength={1000} placeholder="Message Rexy…"
        onChange={e=>setInput(e.target.value)}/>
      <span className="echo-tag">Echo</span>
      <Button type="submit" disabled={!input.trim()} aria-label="Send echo"><ArrowUp size={19}/></Button>
    </form>
  </section>
}
