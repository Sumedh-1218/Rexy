// Extract long grid lines on the device. Only counts and a bounding box leave this function.
export function grid(canvas:HTMLCanvasElement){
  const {width:w,height:h}=canvas
  const pixels=canvas.getContext('2d')!.getImageData(0,0,w,h).data
  const rows=new Uint16Array(h),cols=new Uint16Array(w)
  for(let y=1;y<h;y++)for(let x=1;x<w;x++){
    const i=(y*w+x)*4+1
    if(Math.abs(pixels[i]-pixels[i-4])>19)cols[x]++
    if(Math.abs(pixels[i]-pixels[i-4*w])>19)rows[y]++
  }
  function lines(counts:Uint16Array,threshold:number){
    const found:number[]=[]
    counts.forEach((n,i)=>{if(n>=threshold&&(!found.length||i-found[found.length-1]>5))found.push(i)})
    return found
  }
  const xs=lines(cols,.32*h),ys=lines(rows,.32*w)
  if(xs.length<3||ys.length<3)return
  return {rows:ys.length-1,cols:xs.length-1,x:xs[0]/w,y:ys[0]/h,w:(xs[xs.length-1]-xs[0])/w,h:(ys[ys.length-1]-ys[0])/h,label:'Possible table'}
}

export function sample(c:HTMLCanvasElement){
  c.width=1000;c.height=540
  const g=c.getContext('2d')!
  g.fillStyle='#f5f7fc';g.fillRect(0,0,1000,540)
  g.fillStyle='#24396a';g.font='bold 31px sans-serif';g.fillText('Workshop expenses',48,62)
  g.fillStyle='#e0e9ff';g.fillRect(46,136,908,70)
  g.fillStyle='#ffe4ce';g.fillRect(696,346,258,70)
  const data=[['Item','Cost','Units','Cost per unit'],['Cables','480','4','120'],['Motors','1200','2','600'],
              ['Sensors','360','0','#DIV/0!'],['Wheels','200','4','50']]
  const x=[46,342,534,696,954]
  g.strokeStyle='#8194b8';g.lineWidth=2
  data.forEach((row,i)=>row.forEach((v,j)=>{
    g.strokeRect(x[j],136+i*70,x[j+1]-x[j],70)
    g.fillStyle=i===3&&j===3?'#b04815':'#192f57'
    g.font=(i===0?'bold ':'')+'25px sans-serif';g.fillText(v,x[j]+18,180+70*i)
  }))
}

export function blur(c:HTMLCanvasElement,x:number,y:number,w:number,h:number){
  if(w<1||h<1)return
  const g=c.getContext('2d')!
  g.save()
  g.beginPath();g.rect(x,y,w,h);g.clip()
  g.filter='blur(18px)'
  g.drawImage(c,0,0)
  g.fillStyle='rgba(41,54,78,.74)';g.fillRect(x,y,w,h)
  g.restore()
}

export function draw(c:HTMLCanvasElement,img:CanvasImageSource,w:number,h:number){
  if(!w||!h)throw Error('Could not read the frame.')
  const scale=Math.min(1,1440/Math.max(w,h))
  c.width=Math.max(1,Math.floor(w*scale));c.height=Math.max(1,Math.floor(h*scale))
  const g=c.getContext('2d')!
  g.fillStyle='#fff';g.fillRect(0,0,c.width,c.height)
  g.drawImage(img,0,0,c.width,c.height)
}
