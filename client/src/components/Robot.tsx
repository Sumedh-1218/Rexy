import {useId} from 'react'

const shades=[
  ['#13efbb','#ffbd33'],['#69ffe0','#ff647d'],['#ffbb3c','#ffe699'],['#b797ff','#ff80cd'],
  ['#8a96ff','#52faff'],['#2bf3ff','#86ff68'],['#319aff','#e4ffff'],['#c3a0ff','#ffda62']
]
export function Robot({id}:{id:number}){
  const key=useId().replace(/:/g,'')
  const [a,b]=shades[id]||shades[6]
  const url=(n:string)=>'url(#'+key+n+')'
  const shell=url('case'),chrome=url('edge'),visor=url('mask'),light=url('light')
  const pen={strokeWidth:3.5,strokeLinecap:'round',strokeLinejoin:'round',fill:'none'} as const
  const metal:Record<string,string[]>={
    case:['#ffbd5d','#fff6de','#f2b054','#915322','#3b1c0b','#ffae41'],
    edge:['#bc6526','#fff4bf','#bd7d36','#482816','#1e0f0b','#d98b30'],
    mask:['#684729','#24180f','#090706','#160e08','#6c431b'],
    glass:['#fff5c9','#ca6915','#250f04','#76370a','#ffda80'],
    iris:['#9b4c18','#452309','#0f0905','#3c210d','#ffdd8d'],
    light:['#fff','#fff3b6','#ffca59','#ff861a','#b34404']
  }
  function grad(name:string,colors:string[],radial=false){
    const stops=colors.map((c,i)=><stop key={i} offset={i/(colors.length-1)} stopColor={c} style={metal[name]?{'--gold-stop':metal[name][i]} as React.CSSProperties:undefined}/>)
    return radial?<radialGradient id={key+name} cx=".43" cy=".37" r=".66">{stops}</radialGradient>:
      <linearGradient id={key+name} x1=".35" x2=".61" y1="0" y2="1">{stops}</linearGradient>
  }
  return <svg className="bot" viewBox="0 0 240 260" fill="none" aria-hidden="true">
    <defs>
      {grad('case',['#b5eaff','#f7ffff','#95dafb','#4a9bdc','#165597','#84e1ff'])}
      {grad('edge',['#3275ba','#cfffff','#599acc','#113766','#071d41','#2d7cbe'])}
      {grad('mask',['#34507b','#112846','#041526','#081e42','#254f86'])}
      {grad('glass',['#82e4ff','#247fcd','#071d42','#093a75','#79f8ff'])}
      {grad('light',['#fff','#ebffff','#6cfaff','#268ff5','#1e539c'],true)}
      {grad('iris',['#285594','#0c284f','#04102c','#122c57','#6efaff'],true)}
      {grad('ring',['#f2ffff',a,'#338eed',a,'#fff'])}
      {grad('gold',['#fffeed','#ffe16b','#ed8f16','#ffd253'])}
      <linearGradient id={key+'jet'} x2="0" y2="1"><stop stopColor="#ceffff"/><stop offset=".28" stopColor="#38efff" stopOpacity=".84"/><stop offset="1" stopColor={a} stopOpacity="0"/></linearGradient>
      <filter id={key+'glow'} x="-80%" y="-80%" width="260%" height="260%"><feGaussianBlur stdDeviation="4"/></filter>
    </defs>
    <g className="torso">
      {[-1,1].map(i=><g key={i} transform={'translate('+(120+23*i)+' 216) rotate('+(-i*9)+')'}>
        <path className="plume" d="M-10 5Q-13 23 0 46Q13 23 10 5" fill={url('jet')}/>
        <rect x="-13" y="-8" width="26" height="24" rx="10" fill={shell} stroke="#2762a0" strokeWidth="3"/>
        <ellipse cy="13" rx="9" ry="3" fill={a}/>
      </g>)}
      <path d="M73 172Q72 223 115 226Q161 225 166 175L155 146H88Z" fill={id===1?'#f9ffff':shell} stroke="#296299" strokeWidth="3"/>
      <path d="M84 167L96 206Q120 219 143 206L155 167" fill={visor} stroke="#9edaff" strokeWidth="3"/>
      <ellipse cx="120" cy="160" rx="39" ry="10" fill={chrome}/>
      <circle cx="120" cy="191" r="14" fill="#082642" stroke={a} strokeWidth="2.5"/>
      <path d="M120 177l11 14-11 14-11-14Z" fill={a} filter={url('glow')}/>
      <path d="M120 180l8 11-8 11-8-11Z" fill="#f2ffff" stroke={a} strokeWidth="2"/>
      {[-1,1].map(i=><g key={i} transform={'translate('+(120+55*i)+' 182) scale('+i+' 1)'}>
        <circle r="13" fill={chrome}/>
        <path d="M-3-12C6-22 34-1 29 19Q25 34 7 18Q-8 6-3-12Z" fill={shell} stroke="#3477b9" strokeWidth="2.5"/>
        <path d="M1-9Q6-13 15-3" {...pen} stroke="white" opacity=".8"/>
      </g>)}
      {id===1&&<g {...pen}><path d="M88 163q-11 42 12 42t9-37m-9 37q0 20 31 9t17-31" stroke="#135884"/><circle cx="148" cy="183" r="8" fill={b} stroke="white"/></g>}
      {(id===0||id===2||id===7)&&<g transform="translate(157 170) rotate(12)">
        <rect width="41" height="47" rx="6" fill={id===7?'#574288':'#0c3862'} stroke={b} strokeWidth="3"/>
        <path d="M9 14h22M9 21h16M9 28h13" {...pen} stroke={a}/>
        {id===2&&<rect x="10" y="-4" width="21" height="9" rx="4" fill={b}/>}
        {id===0&&<path d="M8 39l8-5 6 3 12-10" {...pen} stroke={b}/>}
        {id===7&&<path d="M25 0v42l5-7 5 7V0" fill={b}/>}
      </g>}
      {id===0&&<g transform="translate(50 190) rotate(-12)"><circle cy="2" r="21" fill="#ad6213"/><circle r="20" fill={url('gold')} stroke="#fff1a9" strokeWidth="2"/>
        <circle r="16" stroke="#cd8017" strokeWidth="2"/><path d="M-7-9H7M-7-3H7M-5-9Q8-2-5 1L4 10" {...pen} stroke="#97530f"/></g>}
      {id===3&&<g transform="translate(145 178) rotate(8)"><rect width="58" height="37" rx="6" fill="#643ca0" stroke={b} strokeWidth="3"/><path d="M3 4L29 23 55 4M3 34L19 18M55 34L39 18" stroke="#fff0fb" {...pen}/></g>}
      {id===4&&<g {...pen}><path d="M174 186l23-26" stroke="#132657" strokeWidth="10"/><circle cx="199" cy="157" r="24" fill="#14579cd9" stroke={b} strokeWidth="5"/><path d="M185 155q3-11 14-12" stroke="white"/></g>}
    </g>
    <g className="headpiece">
      <path d="M115 44l4-20h3l4 20" fill={chrome}/>
      <circle cx="120" cy="18" r="16" fill={a} opacity=".46" filter={url('glow')}/>
      <circle cx="120" cy="18" r="11" fill={light} stroke="#268dcd" strokeWidth="2"/>
      {id===7&&<ellipse cx="120" cy="29" rx="67" ry="11" stroke={b} strokeWidth="4" transform="rotate(-6 120 29)"/>}
      {id===3&&<path d="M139 11q6 6 0 13m8-18q12 13 0 23" stroke={b} {...pen}/>}
      {(id===2||id===5)&&<path d="M23 105Q18 30 120 31Q222 30 217 105" stroke={id===5?'#17467a':b} {...pen} strokeWidth="9"/>}
      {[1,-1].map(i=><g key={i} transform={'translate('+(120+89*i)+' 106) scale('+i+' 1)'}>
        <rect x="-8" y="-27" width="30" height="54" rx="13" fill={chrome} stroke="#27619c" strokeWidth="3"/>
        <rect x="4" y="-23" width={id===5?20:12} height="46" rx="6" fill={shell}/>
        <path d="M12-14v27" stroke={a} {...pen}/>
      </g>)}
      <path d="M30 97Q31 37 119 37Q210 37 210 97Q214 165 120 165Q26 165 30 97Z" fill={shell} stroke="#2469a4" strokeWidth="3.5"/>
      <path d="M43 74Q75 25 175 51" {...pen} stroke="#fff" opacity=".82"/>
      <path d="M87 41l-4 15m70-15 4 15" stroke="#5ea6ce" {...pen} strokeWidth="2"/>
      <rect x="39" y="57" width="162" height="99" rx="47" fill={visor} stroke={chrome} strokeWidth="5"/>
      <rect x="42" y="60" width="156" height="93" rx="45" stroke="#9cf7ff" strokeOpacity=".52" strokeWidth="2"/>
      <path d="M51 102Q60 55 141 66Q80 73 53 117Z" fill="white" opacity=".15"/>
      <path d="M61 85Q70 71 92 70" stroke="white" opacity=".69" {...pen} strokeWidth="6"/>
      <path d="M155 142q14-1 24-11" stroke={a} opacity=".56" {...pen}/>
      <circle cx="120" cy="106" r="44" fill={a} opacity=".46" filter={url('glow')}/>
      <circle cx="120" cy="106" r="40" fill={url('glass')} stroke={url('ring')} strokeWidth="5"/>
      <circle cx="120" cy="106" r="31" fill="#04142c" stroke="#6fcaff" strokeWidth="2"/>
      <g className="lens"><g className="blink">
        <circle cx="120" cy="106" r="24" fill={url('iris')} stroke={url('ring')} strokeWidth="3"/>
        <circle cx="119" cy="105" r="15" fill="#03142c"/>
        <circle cx="110" cy="94" r="7.5" fill="white"/><circle cx="124" cy="100" r="3" fill="#acebff"/>
        <path d="M115 123q14 4 20-11" stroke={a} opacity=".7" {...pen}/>
      </g></g>
      {id===0&&<path d="M56 120l8-8 5 4 7-13" {...pen} stroke={a}/>}
      {id===1&&<g><rect x="92" y="28" width="56" height="32" rx="9" fill="white" stroke={a} strokeWidth="2"/><path d="M120 34v20M110 44h20" stroke={b} strokeWidth="7"/></g>}
      {id===2&&<path d="M213 126q-1 29-46 20" stroke={b} {...pen} strokeWidth="5"/>}
      {id===4&&<g stroke={b} {...pen}><circle cx="120" cy="106" r="45" strokeDasharray="4 9"/><path d="M161 129l16 17"/></g>}
      {id===5&&<path d="M70 95l-11 11 11 11m98-22 11 11-11 11m-8 5 6-30" stroke={b} {...pen} strokeWidth="5"/>}
      {id===6&&<g fill={b}><path className="scan-ray" d="M53 104h134v3H53z" opacity=".8"/><circle cx="179" cy="90" r="4"/></g>}
    </g>
  </svg>
}
