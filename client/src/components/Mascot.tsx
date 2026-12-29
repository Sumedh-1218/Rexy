import {useEffect,useLayoutEffect,useRef,useState} from 'react'
import {Check,ChevronDown,ChevronsRight,Orbit,Pin,PinOff,RotateCcw,X} from 'lucide-react'
import {agents,vault} from '../lib/data'
import {useShell,update} from '../stores/shell'
import {type Point,type Edge,place,resetBot,reveal,useBot} from '../stores/bot'
import {hideHelp,openTool,selectAgent,toggleDock,useDesk} from '../stores/desk'
import {usePreferences} from '../stores/preferences'
import {Robot} from './Robot'

const clamp=(n:number,a:number,b:number)=>Math.max(a,Math.min(n,b))
const edges:Edge[]=['left','right','top','bottom']
const nearest=({x,y}:Point)=>{
  const gaps=[x,innerWidth-x,y,innerHeight-y]
  return edges[gaps.indexOf(Math.min(...gaps))]
}
const vertical=(e:Edge)=>e==='left'||e==='right'
const rect=(css:string)=>document.querySelector(css)?.getBoundingClientRect()
function layout(){
  const w=innerWidth,h=innerHeight,orb=rect('.core'),top=rect('.hud')?.bottom||80
  const bottom=rect('.entry')?.top||h-140
  const d=Math.round(clamp(Math.min(h*.17,w*.16),w<690?78:108,182))
  const cx=w/2,cy=orb?orb.top+orb.height/2:(top+bottom)/2
  const r=orb?.width||Math.min(w*.52,h*.56)
  const compact=w<690
  const gap=compact?Math.min(116,w*.29):112
  function free(p:Point){
    const x=clamp(p.x,gap,w-gap)
    const y=clamp(p.y,top+d*.44+3,bottom-d*.77-53)
    if(!orb)return {x,y}
    const margin=r*.315+d*.46
    const distance=Math.hypot(x-cx,y-cy)
    if(distance>=margin)return {x,y}
    const side=x<cx?-1:1
    const dx=Math.sqrt(Math.max(0,margin**2-(y-cy)**2))
    if(dx+gap<=cx)return {x:cx+dx*side,y}
    return {x:side<0?gap:w-gap,y:bottom-d*.77-53}
  }
  const normal=free(compact?{x:w-gap,y:cy+r*.46}:{x:cx+r*.505+d*.64,y:cy-d*.10})
  return {w,h,d,top,bottom,cx,cy,normal,free}
}
type Geometry=ReturnType<typeof layout>
function target(g:Geometry){
  const {home,edge,t}=useBot.getState().place
  const {w,h,d}=g
  if(!edge){
    if(!home&&w<=690&&useDesk.getState().hint)return {x:w-57,y:g.bottom-(h<710?175:206)}
    return home?g.free({x:w*home.x,y:h*home.y}):g.normal
  }
  if(vertical(edge))return {x:edge==='left'?d*.04:w-d*.04,y:clamp(t*h,g.top+42,g.bottom-42)}
  const limit=d*.43
  let x=clamp(t*w,limit,w-limit)
  const obstacles=Array.from(document.querySelectorAll(edge==='top'?'.hud button':'.foot button'),el=>el.getBoundingClientRect())
  const candidates=[x,limit,w-limit,...obstacles.flatMap(r=>[r.left-limit,r.right+limit])]
  const open=candidates.filter(c=>c>=limit&&c<=w-limit&&obstacles.every(r=>c<=r.left-limit||c>=r.right+limit))
  if(open.length)x=open.sort((a,b)=>Math.abs(a-x)-Math.abs(b-x))[0]
  return {x,y:edge==='top'?2:h-2}
}
function tuck(p:Point,edge:Edge=p.x<innerWidth/2?'left':'right',temporary=false){
  toggleDock(false)
  if(!temporary)hideHelp()
  place({edge,t:clamp(vertical(edge)?p.y/innerHeight:p.x/innerWidth,0,1)},temporary)
}
function pickerPosition(el:HTMLElement,p:Point,g:Geometry){
  const gap=g.d*.47+14
  const room=(p.x>=g.cx?g.w-p.x:p.x)-gap-12
  const menu=el.classList.contains('bot-menu')
  if(!menu)el.style.maxWidth=Math.max(g.w<690?195:226,Math.floor(room))+'px'
  const w=el.offsetWidth,h=el.offsetHeight
  const fitsRight=p.x+gap+w<g.w-10,fitsLeft=p.x-gap-w>10
  let side=fitsRight?'right':fitsLeft?'left':p.y-g.d*.44>h+14?'above':'below'
  if(p.x<g.cx&&fitsLeft)side='left'
  if(g.w>=690){
    if(p.x>=g.cx&&!fitsRight||p.x<g.cx&&!fitsLeft)side=p.y>g.cy?'above':'below'
  }
  if(menu)side='menu'
  const left=side==='right'?p.x+gap:side==='left'?p.x-gap-w:p.x-w/2
  const top=side==='above'?p.y-g.d*.43-h-12:side==='below'?p.y+g.d*.73+44:p.y-h/2
  const x=clamp(left,10,g.w-w-10),y=clamp(top,10,Math.max(10,g.bottom-h-9))
  el.style.transform='translate3d('+x+'px,'+y+'px,0)'
  el.style.setProperty('--tip',clamp(p.y-y,22,h-22)+'px')
  el.style.setProperty('--tip-x',clamp(p.x-x,24,w-24)+'px')
  el.dataset.side=side
}
function Advice(){
  const {hint,pinned,guided,panes,active}=useDesk()
  const latest=panes.filter(p=>p.kind==='task').pop()
  const [extra,setExtra]=useState('')
  const voice=hint==='voice'||/\b(voice|sound|mic|microphone|wake|hear|speech|talk)\b/i.test(latest?.query||'')
  const failed=hint==='error'||latest?.state==='failed'
  const tab=agents[active].tab
  const open=(fn:()=>void)=>{if(!pinned)hideHelp();fn()}
  const finance=active===0&&!voice&&!failed
  const guide=failed?'Check the WebSocket in System Status. If disconnected, restart Start-Rexy.cmd.':
    voice?'Allow the mic, hold Space to speak and release to send. Esc stops playback.':
    'Try a sample table or schedule. Open Tasks to revisit a result.'
  return <>
    <header><strong>May I help you?<br/>Are you stuck? <span>💡</span></strong>
      <button aria-label={pinned?'Unpin help':'Pin help'} aria-pressed={pinned} onClick={()=>useDesk.setState({pinned:!pinned})}>{pinned?<PinOff/>:<Pin/>}</button>
      <button aria-label="Dismiss help" onClick={()=>hideHelp()}><X/></button>
    </header>
    {(extra||guided||failed||voice)&&<p>{extra||guide}</p>}
    <div className="chips">
      {failed?<button onClick={()=>open(()=>openTool('log'))}>System Status</button>:
        voice?<button onClick={()=>open(()=>update({panel:'settings',voicePage:true}))}>Voice settings</button>:
        <button onClick={()=>open(()=>openTool('vault',tab))}>Open {vault[tab].name} table</button>}
      {finance?<button onClick={()=>setExtra('Cash flow is money received minus money paid during a period. Compare income with expenses in the Finance table.')}>Explain cashflow</button>:
        <button onClick={()=>open(()=>openTool('calendar'))}>Show schedule</button>}
      {voice?<button onClick={()=>setExtra('Enable Listen for “Rexy” in Voice, then say “Rexy, show schedule” while the tab is visible.')}>Wake word</button>:
        <button onClick={()=>setExtra('Click the mic or hold Space outside a text field. Release to send. Press Esc to stop.')}>How to use voice</button>}
    </div>
  </>
}
function Picker({peek}:{peek:()=>void}){
  const {locked,active}=useDesk()
  return <>
    <header><button aria-pressed={!locked} className="automatic" onClick={()=>selectAgent(null)}><Orbit size={16}/>Auto switch{!locked&&<Check size={15}/>}</button>
      <button aria-pressed={locked} onClick={()=>selectAgent(active)}>Manual{locked&&<Check size={15}/>}</button></header>
    <div>{agents.map(({name},i)=><button key={name} aria-pressed={active===i} onClick={()=>selectAgent(i)}>
      <Robot id={i}/>{name}</button>)}</div>
    <footer><button onClick={peek}><ChevronsRight/>Peek at edge</button>
      <button onClick={()=>{resetBot();toggleDock(false)}}><RotateCcw/>Reset</button></footer>
  </>
}

type Drag={id:number;start:Point;from:Point;moved:boolean}
export function Specialist(){
  const {place:position}=useBot()
  const {active,locked,dock,hint,pinned}=useDesk()
  const {playful,autoTuck}=usePreferences()
  const {preview,chat,panel}=useShell()
  const [dragging,dragState]=useState(false)
  const body=useRef<HTMLDivElement>(null),popup=useRef<HTMLDivElement>(null)
  const pos=useRef({x:0,y:0}),goal=useRef({x:0,y:0}),drag=useRef<Drag>()
  const geom=useRef<Geometry>(),swing=useRef(()=>{}),hover=useRef(0),click=useRef(0),last=useRef(0)
  const [moving,setMoving]=useState(false)
  const dropped=useRef(-1000)
  const edge=position.edge
  const peek=()=>{dropped.current=performance.now();tuck(pos.current)}
  function open(){
    if(hint&&!pinned)hideHelp()
    toggleDock()
  }
  useLayoutEffect(()=>{
    const node=body.current!
    const media=matchMedia('(prefers-reduced-motion: reduce)')
    let frame=0,vx=0,vy=0,stamp=0,lookTimer=0
    function paint(){
      const p=pos.current
      node.style.transform='translate3d('+p.x+'px,'+p.y+'px,0)'
      node.style.setProperty('--badge-x',clamp(p.x,94,innerWidth-94)-p.x+'px')
      node.style.setProperty('--lean',clamp(vx*.018,-17,17)+'deg')
      if(popup.current)pickerPosition(popup.current,p,geom.current!)
    }
    function tick(ms:number){
      frame=0
      const delta=clamp((ms-stamp)/1000,.004,.032);stamp=ms
      const p=pos.current,t=goal.current
      const k=drag.current?.moved?38:21
      const damp=Math.exp(-delta*k*.78)
      const f=k*k*delta
      vx=(vx*damp+(t.x-p.x)*f)*damp
      vy=(vy*damp+(t.y-p.y)*f)*damp
      p.x+=vx*delta;p.y+=vy*delta
      if(!playful||media.matches||Math.hypot(t.x-p.x,t.y-p.y)<.35&&Math.hypot(vx,vy)<10){
        vx=vy=0;pos.current={...t};setMoving(false)
      }else frame=requestAnimationFrame(tick)
      paint()
    }
    swing.current=()=>{if(!frame){stamp=performance.now();frame=requestAnimationFrame(tick)}}
    function measure(){
      geom.current=layout()
      node.style.setProperty('--d',geom.current.d+'px')
      if(!drag.current)goal.current=target(geom.current)
      if(!pos.current.x)pos.current={...goal.current}
      paint();swing.current()
    }
    function look(x=geom.current!.cx,y=geom.current!.cy){
      const dx=x-pos.current.x,dy=y-pos.current.y,n=Math.max(110,Math.hypot(dx,dy))
      node.style.setProperty('--eye-x',(playful&&!media.matches?8*dx/n:0)+'px')
      node.style.setProperty('--eye-y',(playful&&!media.matches?6*dy/n:0)+'px')
    }
    function follow(e:PointerEvent){look(e.clientX,e.clientY);clearTimeout(lookTimer);lookTimer=window.setTimeout(()=>look(),1600)}
    measure();look()
    const ro=new ResizeObserver(measure)
    for(const item of document.querySelectorAll('.core,.entry,.scene,.messages'))ro.observe(item)
    window.addEventListener('resize',measure);window.addEventListener('pointermove',follow)
    return ()=>{ro.disconnect();window.removeEventListener('resize',measure);window.removeEventListener('pointermove',follow);clearTimeout(lookTimer);cancelAnimationFrame(frame)}
  },[chat,playful])
  useLayoutEffect(()=>{
    goal.current=target(geom.current!);swing.current()
    const el=popup.current
    if(!el)return
    const sync=()=>pickerPosition(el,pos.current,geom.current!)
    const ro=new ResizeObserver(sync);ro.observe(el);sync()
    return ()=>ro.disconnect()
  },[position,chat,dock,hint,active])
  useEffect(()=>{
    if(preview==='listening'||preview==='speaking'||hint)reveal()
  },[preview,hint])
  useEffect(()=>{
    if(!autoTuck&&useBot.getState().temporary)reveal()
    if(!autoTuck||edge||dragging||hint||dock||panel||preview!=='idle')return
    let idle=0,typing=0
    const schedule=()=>{clearTimeout(idle);idle=window.setTimeout(()=>tuck(pos.current,undefined,true),60000)}
    const type=(e:Event)=>{
      const field=e.target as HTMLInputElement
      if(!field.matches('.entry input'))return
      if(!field.value){clearTimeout(typing);typing=0;return}
      if(!typing)typing=window.setTimeout(()=>{if(field.value&&document.activeElement===field)tuck(pos.current,undefined,true);typing=0},2200)
    }
    schedule()
    window.addEventListener('input',type);window.addEventListener('keydown',schedule);window.addEventListener('pointermove',schedule)
    return ()=>{clearTimeout(idle);clearTimeout(typing);window.removeEventListener('input',type);window.removeEventListener('keydown',schedule);window.removeEventListener('pointermove',schedule)}
  },[autoTuck,dragging,edge,hint,dock,panel,preview])
  useEffect(()=>()=>{clearTimeout(hover.current);clearTimeout(click.current)},[])
  function down(e:React.PointerEvent){
    if(e.button!==0||!e.isPrimary)return
    clearTimeout(hover.current)
    e.currentTarget.setPointerCapture(e.pointerId)
    drag.current={id:e.pointerId,start:{x:e.clientX,y:e.clientY},from:{...pos.current},moved:false}
  }
  function move(e:React.PointerEvent){
    const d=drag.current
    if(!d||d.id!==e.pointerId)return
    const dx=e.clientX-d.start.x,dy=e.clientY-d.start.y
    if(!d.moved&&Math.hypot(dx,dy)<5)return
    if(!d.moved){
      clearTimeout(click.current);toggleDock(false);d.moved=true;dragState(true)
    }
    goal.current={x:d.from.x+dx,y:d.from.y+dy}
    swing.current()
  }
  function release(e:React.PointerEvent){
    const d=drag.current
    if(!d||d.id!==e.pointerId)return
    drag.current=undefined
    if(d.moved){
      dropped.current=performance.now();clearTimeout(hover.current);dragState(false);setMoving(true)
      const g=geom.current!,p={x:e.clientX,y:e.clientY}
      if(e.type==='pointercancel'){goal.current=target(g);swing.current();return}
      const to=goal.current
      if(Math.min(p.x,p.y,g.w-p.x,g.h-p.y,to.x,to.y,g.w-to.x,g.h-to.y)<26)tuck(p,nearest(p))
      else{
        const next=g.free(to)
        place({home:{x:next.x/g.w,y:next.y/g.h},edge:null})
      }
      last.current=0
    }else if(e.type==='pointerup'){
      clearTimeout(click.current)
      if(edge){last.current=0;reveal()}
      else if(performance.now()-last.current<320&&last.current){last.current=0;peek()}
      else{last.current=performance.now();click.current=window.setTimeout(open,330)}
    }
  }
  return <div className="specialist" data-play={playful} data-edge={dragging?'':edge||''}
      data-moving={moving||dragging} data-drag={dragging} data-state={preview}>
    <div ref={body} className="bot-anchor">
      <div className="radar" aria-hidden="true"><i/><i/><i/></div>
      <button className="current-bot" aria-label={edge?'Reveal agent':'Choose active agent'} aria-expanded={dock}
        title={edge?'Show specialist':'Drag me · Click to choose · Double-click to peek'}
        onPointerDown={down} onPointerMove={move} onPointerUp={release} onPointerCancel={release} onLostPointerCapture={release}
        onPointerEnter={e=>{if(edge&&e.pointerType==='mouse'&&!e.buttons&&performance.now()-dropped.current>650)hover.current=window.setTimeout(reveal,280)}}
        onPointerLeave={()=>clearTimeout(hover.current)}
        onClick={e=>{if(!e.detail)edge?reveal():open()}}
        onKeyDown={e=>{
          if(!e.key.startsWith('Arrow'))return
          e.preventDefault()
          const g=geom.current!,p=pos.current
          const x=p.x+(e.key==='ArrowLeft'?-24:e.key==='ArrowRight'?24:0),y=p.y+(e.key==='ArrowUp'?-24:e.key==='ArrowDown'?24:0)
          place({home:{x:clamp(x/g.w,0,1),y:clamp(y/g.h,0,1)},edge:null})
        }}>
        <span key={active} className="bot-art"><Robot id={active}/></span>
      </button>
      <div className="jets" aria-hidden="true"><i/><i/></div>
      <div className="landing" aria-hidden="true"/>
      <button className="agent-badge" aria-label="Agent options" aria-expanded={dock} onClick={open}><b>{locked?'MANUAL':'AUTO'}</b> · {agents[active].name}<ChevronDown size={14}/></button>
    </div>
    {(!edge||dragging)&& (dock||hint)&&<div ref={popup} role="group" aria-label={dock?'Specialists':'Co-Pilot'}
      className={dock?'bot-menu surface':'copilot'}>{dock?<Picker peek={peek}/>:<Advice key={active+'-'+hint}/>}</div>}
  </div>
}
