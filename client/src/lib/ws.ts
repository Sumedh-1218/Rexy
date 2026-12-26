import {voice} from './voice'
import {useCallback,useEffect,useRef,useState} from 'react'
import type {OrbState} from '../components/Orb'

export type Message={role:'user'|'assistant'|'system';text:string}
type Services={postgres:string;redis:string}
const initial:Services={postgres:'unavailable',redis:'unavailable'}
const host='127.0.0.1:8765'
export function useCore(){
  const socket=useRef<WebSocket|null>(null)
  const [connected,setConnected]=useState(false)
  const [active,setActive]=useState<'online'|'local'>('local')
  const [services,setServices]=useState(initial)
  const [messages,setMessages]=useState<Message[]>([])
  const [lastPong,setPong]=useState('Waiting')
  const [reported,setReported]=useState<OrbState>('idle')
  const append=useCallback((msg:Message)=>setMessages(prev=>[...prev.slice(-79),msg]),[])
  useEffect(()=>{
    let stopped=false, retry=0, timer=0, pong=0
    const controller=new AbortController()
    async function refresh(){
      try{
        const res=await fetch(`http://${host}/health/providers`,{signal:controller.signal})
        if(!res.ok) throw Error()
        const body=await res.json()
        if(!stopped){setActive(body.active==='online'?'online':'local');setServices(body.services||initial)}
      }catch{if(!stopped){setServices(initial);setActive('local')}}
    }
    function connect(){
      const ws=new WebSocket(`ws://${host}/ws?user_id=1`)
      socket.current=ws
      ws.onopen=()=>{
        if(stopped)return
        setConnected(true)
        voice.append=append
        voice.connect(data=>{
          if(ws.readyState!==WebSocket.OPEN)return false
          ws.send(JSON.stringify(data))
          return true
        })
        const ping=()=>{
          if(ws.readyState!==WebSocket.OPEN)return
          ws.send('{"type":"ping"}')
          pong=window.setTimeout(()=>ws.close(),4500)
          void refresh()
        }
        ping(); timer=window.setInterval(ping,6000)
      }
      ws.onmessage=event=>{
        if(stopped)return
        try{
          const m=JSON.parse(event.data)
          voice.receive(m)
          if(m.type==='pong'){clearTimeout(pong);setPong(new Date().toLocaleTimeString())}
          if(m.type==='echo'&&typeof m.text==='string')append({role:'assistant',text:m.text})
          if(m.type==='state')setReported(m.orb)
        }catch{/* Ignore non-protocol messages. */}
      }
      ws.onclose=()=>{
        voice.disconnect()
        clearInterval(timer);clearTimeout(pong)
        if(!stopped){setConnected(false);setServices(initial);retry=window.setTimeout(connect,2500)}
      }
    }
    connect()
    return ()=>{stopped=true;clearTimeout(retry);clearTimeout(pong);clearInterval(timer);socket.current?.close()}
  },[append])
  function echo(text:string){
    if(socket.current?.readyState!==WebSocket.OPEN){
      append({role:'system',text:'Start the local server to test the echo. Your text was not sent.'})
      return false
    }
    socket.current.send(JSON.stringify({type:'echo',text}))
    append({role:'user',text})
    return true
  }
  const signal=useCallback((orb:OrbState)=>{
    if(socket.current?.readyState===WebSocket.OPEN)socket.current.send(JSON.stringify({type:'state',orb}))
  },[])
  return {messages,echo,signal,reported,services,lastPong,connected,mode:connected?active:'offline'}
}
export type Core=ReturnType<typeof useCore>
