import {usePreferences} from '../stores/preferences'
export type Frame={seq:number;bargeMs:number;leading?:Float32Array[];level:number;audio:number;active:boolean;barge:boolean;pcm:Float32Array|null}

export class Sound {
  private context?:AudioContext
  private meter?:AudioWorkletNode
  private tone?:BiquadFilterNode
  private settings={warmth:0,barge:true,sensitivity:50}
  private source?:MediaStreamAudioSourceNode
  private loading?:Promise<void>
  private request?:Promise<MediaStream>
  private nodes=new Set<AudioBufferSourceNode>()
  private next=0
  private generation=0
  private wanted=false
  get rate(){return this.context?.sampleRate||48000}
  get mic(){return !!this.source}
  get pending(){return this.nodes.size}
  private seq=0
  constructor(private frame:(frame:Frame)=>void,private ended:()=>void,private lost:()=>void,private warn:(kind:'suspended'|'audio_drop')=>void){}
  configure(warmth:number,barge:boolean,sensitivity:number){
    this.settings={warmth,barge,sensitivity}
    this.meter?.port.postMessage(this.settings)
    if(this.tone)this.tone.gain.setTargetAtTime(warmth*7,this.context!.currentTime,.03)
  }
  async init(){
    const ctx=this.context??=new AudioContext({latencyHint:'interactive'})
    const resume=ctx.resume()
    await (this.loading??=ctx.audioWorklet.addModule('/voice-meter.js').then(()=>{
      const meter=this.meter=new AudioWorkletNode(ctx,'rexy-meter',{
        numberOfInputs:2,numberOfOutputs:1,outputChannelCount:[1],channelCount:1,channelCountMode:'explicit'
      })
      meter.port.onmessage=e=>{
        if(this.mic&&this.seq&&e.data.seq!==this.seq+1)this.warn('audio_drop')
        this.seq=e.data.seq
        this.frame(e.data)
      }
      ctx.onstatechange=()=>{if((this.mic||this.pending)&&ctx.state!=='running')this.warn('suspended')}
      meter.onprocessorerror=()=>this.warn('audio_drop')
      this.tone=ctx.createBiquadFilter()
      this.tone.type='lowshelf'
      this.tone.frequency.value=400
      this.tone.gain.value=this.settings.warmth*7
      meter.port.postMessage(this.settings)
      meter.connect(this.tone).connect(ctx.destination)
    }))
    await resume
  }
  async open(){
    if(usePreferences.getState().micOff)throw Error('Enable microphone in Permissions.')
    this.wanted=true
    await this.init()
    if(!this.wanted||this.source)return
    const promise=this.request??=navigator.mediaDevices.getUserMedia({audio:{
      channelCount:1,echoCancellation:true,noiseSuppression:true,autoGainControl:true
    }})
    try{
      const stream=await promise
      if(!this.wanted){stream.getTracks().forEach(t=>t.stop());return}
      if(!this.source){
        window.dispatchEvent(new Event('rexy-microphone'))
        this.source=this.context!.createMediaStreamSource(stream)
        const track=stream.getAudioTracks()[0]
        track.onmute=()=>{if(this.source?.mediaStream===stream)this.warn('audio_drop')}
        track.onended=()=>{if(this.source?.mediaStream===stream){this.release();this.lost()}}
        this.source.connect(this.meter!,0,0)
      }
    }finally{this.request=undefined}
  }
  release(){
    this.wanted=false
    this.source?.disconnect()
    this.source?.mediaStream.getTracks().forEach(t=>t.stop())
    this.source=undefined
  }
  arm(){this.meter?.port.postMessage('play')}
  async enqueue(base64:string){
    const ctx=this.context!, generation=this.generation
    const raw=Uint8Array.from(atob(base64),ch=>ch.charCodeAt(0))
    const buffer=await ctx.decodeAudioData(raw.buffer)
    if(generation!==this.generation)return false
    const node=ctx.createBufferSource()
    node.buffer=buffer
    node.connect(this.meter!,0,1)
    node.onended=()=>{
      node.disconnect()
      if(this.nodes.delete(node)&&!this.pending)this.ended()
    }
    this.nodes.add(node)
    const start=Math.max(ctx.currentTime,this.next)
    this.next=start+buffer.duration
    node.start(start)
    return true
  }
  stop(){
    this.generation++
    this.meter?.port.postMessage('stop')
    for(const node of this.nodes){node.stop();node.disconnect()}
    this.nodes.clear()
    this.next=0
    window.speechSynthesis?.cancel()
  }
}

// Convert 20 ms mono worklet frames to signed little-endian 16 kHz PCM.
export function pcm16(frames:Float32Array[],rate:number){
  const size=frames[0].length
  const ratio=rate/16000
  const out=new Int16Array(Math.floor(frames.length*size/ratio))
  let index=0
  for(let i=0;i<out.length;i++){
    const end=Math.floor((i+1)*ratio)
    let sum=0
    const start=index
    for(;index<end;index++)sum+=frames[Math.floor(index/size)][index%size]
    out[i]=Math.round(32767*Math.max(-1,Math.min(1,sum/(end-start))))
  }
  return out
}
