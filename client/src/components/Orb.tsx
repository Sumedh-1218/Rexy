import {Component, useEffect, useMemo, useRef, useState, type ReactNode} from 'react'
import {Canvas, useFrame, useThree} from '@react-three/fiber'
import * as THREE from 'three'
import {Molten} from './Molten'
import {Liquid} from './liquid'
import {agents,type states} from '../lib/data'

export type OrbState = typeof states[number]
export interface OrbProps {
  state: OrbState
  audioAmplitude?: number
  activeAgents?: string[]
  theme: 'light'|'dark'
  onPress?: () => void
}

function Engine({state,theme,audioAmplitude=0,activeAgents=[],still}:OrbProps & {still:boolean}) {
  const group=useRef<THREE.Group>(null!)
  const halo=useRef<THREE.Group>(null!)
  const particles=useRef<THREE.Points>(null!)
  const material=useMemo(()=>new Liquid(),[])
  const elapsed=useRef(0)
  const spin=useRef({halo:0,particles:0})
  const fps=useRef({frames:0,seconds:0,quality:1})
  const invalidate=useThree(s=>s.invalidate)
  const agent=agents.find(a=>activeAgents.includes(a.name))
  const accent=state==='permission_gate'?'#ff9e2c':state==='offline'?'#b196ff':
    state==='routing'&&agent?agent.color:'#933aff'
  const dots=useMemo(()=>{
    const data=new Float32Array(840*3)
    for(let i=0;i<840;i++){
      const a=i*2.39996, radius=1.09+.62*((i*73)%179)/179
      data.set([Math.sin(a)*radius,Math.cos(a)*radius,Math.sin(127*i)*.65],3*i)
    }
    return data
  },[])
  useEffect(()=>{invalidate()},[state,theme,audioAmplitude,still,invalidate])
  useEffect(()=>()=>material.dispose(),[material])
  useFrame((_,delta)=>{
    const d=Math.min(delta,.08), t=still?0:(elapsed.current+=delta)
    const sound=Math.max(0,Math.min(1,audioAmplitude))
    const level=state==='speaking'?sound:state==='listening'?.67+sound*.33:state==='thinking'?.82:0
    const smooth=(a:number,b:number)=>still?b:THREE.MathUtils.damp(a,b,6,d)
    const u=material.uniforms
    u.time.value=t
    u.energy.value=smooth(u.energy.value,level)
    const target=1.05+.033*Math.sin(Math.PI*t/2)+(state==='listening'?.084:state==='speaking'?.13*level:0)
    group.current.scale.setScalar(smooth(group.current.scale.x,target))
    group.current.rotation.y=.24*Math.sin(t*.35)
    spin.current.halo+=still?0:d*(state==='routing'?.55:.073)
    halo.current.rotation.z=spin.current.halo
    halo.current.rotation.x=.14*Math.sin(t*.69)
    halo.current.scale.setScalar(state==='listening'?1+.046*Math.sin(t*5):1)
    spin.current.particles+=still?0:d*(state==='thinking'?-.72:-.035)
    particles.current.rotation.z=spin.current.particles
    const perf=fps.current
    perf.frames++; perf.seconds+=delta
    if(perf.seconds>1.5){
      const rate=perf.frames/perf.seconds
      perf.quality=rate<35?.36:rate>53?1:perf.quality
      perf.frames=perf.seconds=0
    }
    particles.current.geometry.setDrawRange(0,Math.floor((state==='thinking'?840:285)*(still?.4:perf.quality)))
  })
  return <>
    <group ref={group}><mesh>
      <icosahedronGeometry args={[1,48]}/>
      <primitive object={material} attach="material"/>
    </mesh></group>
    <group ref={halo}>
      {[[1.38,1.13,.5],[1.58,-1.26,-.29],[1.25,.83,1.13],[1.65,1.47,.16]].map(([r,x,z],i)=>
        <group key={i} rotation={[0,0,z]}>
          <group rotation={[x,0,0]}>
            <mesh>
              <torusGeometry args={[r,.003,6,180]}/>
              <meshBasicMaterial color={accent} transparent opacity={.36}/>
            </mesh>
            <mesh position={[r,0,0]}>
              <sphereGeometry args={[i===1?.029:.019,12,10]}/>
              <meshBasicMaterial color={accent}/>
            </mesh>
          </group>
        </group>)}
      {['permission_gate','offline','listening'].includes(state)&&<mesh>
        <torusGeometry args={[1.25,.012,8,160]}/><meshBasicMaterial color={accent}/>
      </mesh>}
    </group>
    <points ref={particles}>
      <bufferGeometry><bufferAttribute attach="attributes-position" args={[dots,3]}/></bufferGeometry>
      <pointsMaterial color={accent} size={.012} transparent opacity={.59} depthWrite={false}/>
    </points>
  </>
}

class Boundary extends Component<{children:ReactNode;fallback:ReactNode},{failed:boolean}> {
  state={failed:false}
  static getDerivedStateFromError(){return {failed:true}}
  render(){return this.state.failed?this.props.fallback:this.props.children}
}

function lacksWebGL(){
  try{
    const gl=document.createElement('canvas').getContext('webgl2')
    if(!gl)return true
    gl.getExtension('WEBGL_lose_context')?.loseContext()
    return false
  }catch{return true}
}
export default function Orb(props:OrbProps) {
  const [still,setStill]=useState(()=>matchMedia('(prefers-reduced-motion: reduce)').matches)
  const [lost,setLost]=useState(lacksWebGL)
  useEffect(()=>{
    const media=matchMedia('(prefers-reduced-motion: reduce)')
    const change=()=>setStill(media.matches)
    media.addEventListener('change',change)
    return ()=>media.removeEventListener('change',change)
  },[])
  const fallback=<div className="fallback" style={{transform:'scale('+(1+(still&&props.theme==='dark'?0:(props.audioAmplitude||0)*.1))+')'}}><div/><i/><i/></div>
  return <button type="button" aria-label={props.onPress?'Toggle voice capture':'Rexy orb'} className="orb" data-state={props.state} onClick={props.onPress}>
    <svg className="dial" viewBox="0 0 400 400" aria-hidden="true">
      <circle cx="200" cy="200" r="181" fill="none" stroke="currentColor" opacity=".2" strokeWidth=".75"/>
      <circle cx="200" cy="200" r="164" fill="none" stroke="currentColor" strokeDasharray="1 6" opacity=".35"/>
      {Array.from({length:120},(_,i)=><path key={i} d={i%10?'M200 14v3':'M200 10v8'}
        transform={`rotate(${i*3} 200 200)`} stroke="currentColor" opacity={i%10?.3:.8}/>)}
      {[0,1,2,3].map(i=><g key={i} transform={`rotate(${i*90} 200 200)`} fill="none" stroke={i%2?'currentColor':'var(--accent2)'}>
        <path d="M162 23 Q200 15 238 23" strokeWidth="1.5"/>
        <circle cx="200" cy="19" r="2.4" fill="currentColor"/>
        <path d="M131 45 Q158 33 190 31" strokeDasharray="2 3"/>
      </g>)}
    </svg>
    <Boundary fallback={fallback}>
      {lost?fallback:<Canvas camera={{position:[0,0,5],fov:40}} dpr={[1,1.6]} frameloop={still||props.theme==='dark'?'demand':'always'}
        gl={{antialias:true,alpha:true}} fallback={fallback} onCreated={({gl})=>{
          gl.domElement.addEventListener('webglcontextlost',()=>setLost(true),{once:true})
        }}>
        {props.theme==='dark'?<Molten {...props} still={still}/>:<Engine {...props} still={still}/>}
      </Canvas>}
    </Boundary>
    {props.state==='thinking' && <div className="code-rain" aria-hidden="true">
      {Array.from({length:16},(_,i)=><span key={i} style={{transform:`rotate(${i*22.5}deg)`}}><i style={{animationDelay:-i*.14+'s'}}>01 10</i></span>)}
    </div>}
  </button>
}
