import {useEffect,useMemo,useRef} from 'react'
import {useFrame,useThree} from '@react-three/fiber'
import * as THREE from 'three'
import type {OrbProps} from './Orb'

// Project the visible hemisphere analytically. The same pass shades its corona and shock fronts.
const vertex=`
varying vec2 xy;
void main(){xy=position.xy;gl_Position=vec4(xy,0.,1.);}
`
const fragment=`
varying vec2 xy;
uniform float t,spin,radius,power,scan,lockRing,sleeping,listen,quality;
mat2 rot(float a){float s=sin(a),c=cos(a);return mat2(c,s,-s,c);}
float hash(vec2 p){
  vec3 q=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973));
  q+=dot(q,q.yzx+33.33);
  return fract((q.x+q.y)*q.z);
}
float noise(vec2 p){
  vec2 a=floor(p),u=fract(p);u=u*u*(3.-2.*u);
  return mix(mix(hash(a),hash(a+vec2(1,0)),u.x),mix(hash(a+vec2(0,1)),hash(a+1.),u.x),u.y);
}
float cloud(vec2 p){
  mat2 m=mat2(1.62,1.23,-1.23,1.62);
  float b=.55*noise(p);p=m*p+3.;b+=.27*noise(p);
  p=m*p+3.;b+=.13*noise(p);
  if(quality>.55)b+=.05*noise(m*p+3.);
  return b;
}
float line(float x,float w){return exp(-abs(x)/w);}
vec3 fire(float f){
  return 1.-exp(-vec3(1.75*f,.52*f*f,.095*f*f*f));
}
void main(){
  vec2 p=xy/radius;
  float r=length(p),a=atan(p.y,p.x+.00001);
  vec2 dir=p/max(.001,r);
  float fade=1.-smoothstep(.82,1.,length(xy));
  float angle=a-spin;
  float heat=.09*line(r-1.,.31)+.17*line(r-1.,.092);
  float rays=noise(dir*84.+t*.12);
  heat+=.15*rays*rays*line(r-1.02,.21);
  if(r<1.42){
    vec3 n=vec3(p,sqrt(max(0.,1.-r*r)));
    float speed=t*.25;
    n.xy=rot(-spin*.20+.82*r-.23)*n.xy;
    n.xz=rot(.29*sin(speed*.7))*n.xz;
    n.yz=rot(.45)*n.yz;
    vec2 uv=(n.xy+n.z*vec2(.34,-.19))*2.28;
    vec2 flow=vec2(cloud(uv+speed*.39),cloud(uv*1.22-speed*.37+8.));
    vec2 warp=(flow-.5)*1.17;
    float h=cloud(uv+warp+vec2(-speed*.68,2.));
    float f=cloud(uv*2.46+warp*3.5+h*2.+speed*.55);
    float vein=abs(h-.51+.15*(f-.45));
    float bands=line(vein,.058)+.94*line(vein,.013)+.48*line(vein-.078,.009);
    float sparks=pow(max(0.,noise(uv*93.+warp*7.)-.53)*2.,4.);
    float surface=.055+f*f*.68+bands*(.4+f*f*2.4)+.73*sparks;
    float core=1.42*exp(-r*r*6.)+3.8*exp(-r*r*37.);
    float rim=r-1.+.029*(f-.48);
    float limb=line(rim,.027)*1.12+line(rim,.005)*1.65;
    float flame=line(rim-(h-.55)*.26,.036)*(.53+f+sparks);
    heat+=(surface+core)*(1.-smoothstep(.94,1.013,rim+1.))+limb+flame;
    heat+=line(rim,.11)*(.18+1.48*pow(f,3.));
  }
  heat*=1.+.33*power;
  float shine=line(p.y,.011)*(.13+.98*line(p.x,.36))+.10*line(p.y,.082)*line(p.x,.79);
  vec3 col=fire(heat+shine);
  float rings=0.;
  float pixel=max(.002,fwidth(r)*.53);
  for(int i=0;i<4;i++){
    float j=float(i),d=r-1.105-j*.128;
    float theta=angle*(1.+j)+j*1.9;
    float arc=smoothstep(-.4,.95,cos(theta))*.85+.1;
    rings+=arc*(line(d,pixel)*.86+line(d,.017)*.088+line(d+.024,pixel*.65)*.34);
  }
  float front=fract(t*.69);
  rings+=listen*line(r-1.03-front*.55,.012)*(1.-front)*1.6;
  rings+=lockRing*(line(r-1.18,.009)+line(r-1.21,.005)*step(.35,fract(a*6.3662)));
  rings+=scan*line(r-1.09-.17*sin(angle*3.),.007)*smoothstep(.7,.95,cos(angle*9.));
  col+=vec3(1.,.53,.12)*rings;
  col=mix(col,col*vec3(.78,.68,.54),sleeping);
  float alpha=max(1.-smoothstep(1.0,1.08,r),max(col.r,max(col.g,col.b)));
  gl_FragColor=vec4(clamp(col/max(alpha,.001),0.,1.),clamp(alpha,0.,1.)*fade);
}`

const sparksVertex=`
uniform float t,spin,radius,power,scan,lockRing,density;
varying vec3 ray;
void main(){
  float life=fract(position.z+t*(.22+position.y*.24));
  float a=position.x+spin*.17+life*(.08+scan*.72);
  float size=.9+position.y*position.y*3.5;
  float r=.935+life*life*(.36+.41*position.y);
  vec2 dir=vec2(cos(a),sin(a));
  gl_Position=vec4(dir*r*radius,0.,1.);
  gl_PointSize=size*density*(1.+power*.65+life);
  ray=vec3(dir,(1.-life*life)*(.4+position.y)*(.9+.5*power)*(1.-.7*lockRing));
}`
const sparksFragment=`
varying vec3 ray;
void main(){
  vec2 p=gl_PointCoord-.5;p.y=-p.y;
  vec2 d=vec2(dot(ray.xy,p),dot(vec2(-ray.y,ray.x),p));
  float f=exp(-12.*dot(d,d)-135.*d.y*d.y);
  gl_FragColor=vec4(1.,.29+.55*f,.06+.32*f,f*ray.z);
}`

export function Molten({state,audioAmplitude=0,still}:OrbProps & {still:boolean}){
  const points=useRef<THREE.Points>(null!)
  const perf=useRef({frames:0,seconds:0,quality:1})
  const invalidate=useThree(s=>s.invalidate),setDpr=useThree(s=>s.setDpr)
  const uniforms=useMemo(()=>({
    t:{value:0},spin:{value:0},radius:{value:.565},power:{value:0},scan:{value:0},
    lockRing:{value:0},sleeping:{value:0},listen:{value:0},density:{value:1},quality:{value:1}
  }),[])
  const seeds=useMemo(()=>{
    const v=new Float32Array(1440*3)
    for(let i=0;i<v.length/3;i++)v.set([i*2.399963,(i*73%193)/193,(i*107%251)/251],i*3)
    return v
  },[])
  useEffect(()=>{
    const base=Math.min(window.devicePixelRatio||1,1.6)
    setDpr(base)
    if(still)return
    let frame=0,last=0
    function tick(time:number){
      if(time-last>=16){last=Math.max(time-1,last+1000/60);invalidate()}
      frame=requestAnimationFrame(tick)
    }
    frame=requestAnimationFrame(tick)
    return ()=>{cancelAnimationFrame(frame);setDpr(base)}
  },[invalidate,setDpr,still])
  useEffect(()=>{invalidate()},[state,still,audioAmplitude,invalidate])
  useFrame(({gl},delta)=>{
    const q=perf.current,u=uniforms,d=Math.min(delta,.065)
    const level=THREE.MathUtils.clamp(audioAmplitude,0,1)
    const follow=(v:{value:number},target:number)=>{v.value=still?target:THREE.MathUtils.damp(v.value,target,9,d)}
    follow(u.power,state==='speaking'?.23+level:state==='listening'?.3+.63*level:state==='thinking'?.44:0)
    follow(u.scan,state==='thinking'?1:state==='routing'?.65:0)
    follow(u.listen,Number(state==='listening'))
    follow(u.lockRing,Number(state==='permission_gate'))
    follow(u.sleeping,Number(state==='offline'))
    if(!still){
      u.t.value+=d*(1+1.44*u.scan.value-.76*u.lockRing.value-.46*u.sleeping.value)
      u.spin.value+=d*(state==='routing'?2.45:state==='permission_gate'?0:.2+u.scan.value*.6)
      q.frames++;q.seconds+=delta
      if(q.seconds>2){
        const rate=q.frames/q.seconds
        const next=rate<38?Math.max(.35,q.quality-.25):rate>55?Math.min(1,q.quality+.1):q.quality
        if(q.quality!==next)setDpr(Math.max(.75,Math.min(window.devicePixelRatio||1,1.6)*Math.sqrt(next)))
        q.quality=next;q.frames=q.seconds=0
      }
    }
    u.radius.value=.565+(still?0:.012*Math.sin(u.t.value*Math.PI*.5)+.047*u.power.value)
    u.quality.value=still?1:q.quality
    u.density.value=gl.getPixelRatio()
    points.current.geometry.setDrawRange(0,Math.floor((still?.43:q.quality)*(900+u.scan.value*540)))
  })
  return <>
    <mesh frustumCulled={false} renderOrder={1}>
      <planeGeometry args={[2,2]}/>
      <shaderMaterial vertexShader={vertex} fragmentShader={fragment} uniforms={uniforms}
        transparent depthWrite={false} toneMapped={false}/>
    </mesh>
    <points ref={points} frustumCulled={false} renderOrder={2}>
      <bufferGeometry><bufferAttribute attach="attributes-position" args={[seeds,3]}/></bufferGeometry>
      <shaderMaterial vertexShader={sparksVertex} fragmentShader={sparksFragment} uniforms={uniforms}
        transparent depthWrite={false} blending={THREE.AdditiveBlending} toneMapped={false}/>
    </points>
  </>
}
