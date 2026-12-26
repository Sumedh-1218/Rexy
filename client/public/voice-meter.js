// Process both streams on the audio render thread. Input 0 is the microphone.
// Input 1 is the decoded local voice. Never route microphone audio to output.
class VoiceMeter extends AudioWorkletProcessor {
  constructor(){
    super()
    this.block=new Float32Array(Math.round(sampleRate*.02))
    this.used=this.power=this.out=this.high=0
    this.floor=.002
    this.playing=false
    this.muted=false
    this.port.onmessage=({data})=>{
      this.playing=data==='play'
      this.muted=data==='stop'
      this.high=0
    }
  }
  process(inputs,outputs){
    const mic=inputs[0][0], speech=inputs[1][0], output=outputs[0][0]
    for(let i=0;i<output.length;i++){
      const x=mic?.[i]||0, y=speech?.[i]||0
      output[i]=this.muted?0:y
      this.block[this.used++]=x
      this.power+=x*x
      this.out+=y*y
      if(this.used===this.block.length){
        const level=Math.sqrt(this.power/this.used), audio=Math.sqrt(this.out/this.used)
        const active=level>Math.max(this.playing?.024:.011,this.floor*3)
        if(!active&&!this.playing)this.floor=.96*this.floor+.04*level
        this.high=active?this.high+1:0
        const barge=this.playing&&this.high>=3
        if(barge){this.playing=false;this.muted=true}
        this.port.postMessage({level,audio,active,barge,pcm:mic&&!this.playing?this.block:null})
        this.used=this.power=this.out=0
      }
    }
    return true
  }
}
registerProcessor('rexy-meter',VoiceMeter)
