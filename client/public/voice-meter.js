// Process both streams on the audio render thread. Input 0 is the microphone.
// Input 1 is the decoded local voice. Never route microphone audio to output.
class VoiceMeter extends AudioWorkletProcessor {
  constructor(){
    super()
    this.block=new Float32Array(Math.round(sampleRate*.02))
    this.used=this.power=this.out=this.high=0
    this.history=new Float32Array(this.block.length*10)
    this.write=this.seq=this.reference=this.sample=this.onset=0
    this.leading=[]
    this.floor=.002
    this.playing=false
    this.muted=false
    this.barge=true
    this.sensitivity=50
    this.port.onmessage=({data})=>{
      if(typeof data==='object'){
        this.barge=data.barge
        this.sensitivity=data.sensitivity
        return
      }
      this.playing=data==='play'
      this.muted=data==='stop'
      this.leading=[]
      this.high=0
    }
  }
  // Compare speech against the last 180 ms of local output after browser AEC.
  echo(){
    if(this.reference<.003)return false
    const h=this.history,n=this.block.length
    for(let lag=0;lag<=n*9;lag+=4){
      let xy=0,xx=0,yy=0,sx=0,sy=0,k=0
      for(let i=0;i<n;i+=12){
        const x=this.block[i],y=h[(this.write-n-lag+i+h.length)%h.length]
        xy+=x*y;xx+=x*x;yy+=y*y;sx+=x;sy+=y;k++
      }
      xy-=sx*sy/k;xx-=sx*sx/k;yy-=sy*sy/k
      if(xx*yy>1e-8&&xy*xy>.60*xx*yy)return true
    }
    return false
  }
  process(inputs,outputs){
    const mic=inputs[0][0], speech=inputs[1][0], output=outputs[0][0]
    for(let i=0;i<output.length;i++){
      const x=mic?.[i]||0, y=speech?.[i]||0
      output[i]=this.muted?0:y
      this.history[this.write]=output[i]
      this.write=(this.write+1)%this.history.length
      this.sample++
      this.block[this.used++]=x
      this.power+=x*x
      this.out+=y*y
      if(this.used===this.block.length){
        const level=Math.sqrt(this.power/this.used), audio=Math.sqrt(this.out/this.used)
        const factor=2**((50-this.sensitivity)/50)
        this.reference=Math.max(audio,this.reference*.82)
        const active=level>(this.playing?Math.max(.024,this.floor*3,this.reference*.15):Math.max(.011*factor,this.floor*(1+2*factor)))
          &&!(this.playing&&this.echo())
        if(active&&this.playing&&this.barge)this.leading.push(this.block.slice())
        else this.leading=[]
        if(!active&&!this.playing)this.floor=.96*this.floor+.04*level
        if(active&&!this.high)this.onset=this.sample-this.used
        this.high=active?this.high+1:0
        const barge=this.barge&&this.playing&&this.high>=3
        if(barge){this.playing=false;this.muted=true}
        this.port.postMessage({seq:++this.seq,level,audio,active,barge,bargeMs:barge?1000*(this.sample-this.onset)/sampleRate:0,leading:barge?this.leading:undefined,
          pcm:mic&&!this.playing?this.block:null})
        this.used=this.power=this.out=0
      }
    }
    return true
  }
}
registerProcessor('rexy-meter',VoiceMeter)
