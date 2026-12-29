// Exercise the shipped worklet at two real device rates with deterministic PCM.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const vm = require('node:vm')
const path = require('node:path')
const code=fs.readFileSync(path.resolve(__dirname,'../client/public/voice-meter.js'),'utf8')
for(const sampleRate of [44100,48000]){
  let Meter, barge=0
  class AudioWorkletProcessor {
    port={postMessage:f=>{if(f.barge)barge++}}
  }
  vm.runInNewContext(code,{sampleRate,AudioWorkletProcessor,registerProcessor:(_,c)=>{Meter=c}})
  const sound=new Meter()
  const run=(input,voice)=>{
    const out=new Float32Array(128)
    sound.process([[new Float32Array(128).fill(input)],[new Float32Array(128).fill(voice)]],[[out]])
    return out.some(x=>x!==0)
  }
  // A delayed copy of local speech should never trigger the interrupt detector.
  const mode=data=>sound.port.onmessage({data})
  assert(!run(.2,0),'Mic must never feed back into output')
  mode('play')
  for(let i=0;i<100;i++)assert(run(.001,.3))
  assert.equal(barge,0)
  const wave=new Float32Array(128)
  for(let block=0;block<96;block++){
    for(let i=0;i<128;i++)wave[i]=.21*Math.sin(.061*(block*128+i))
    sound.process([[wave.map(x=>x*.55)],[wave]],[[new Float32Array(128)]])
  }
  assert.equal(barge,0,'Correlated playback echo caused barge-in')
  for(let i=0;i<12;i++)run(.001,.3)
  let samples=0
  while(run(.1,.3)){
    samples+=128
    assert(samples<sampleRate*.2,'VAD exceeded 200 ms')
  }
  assert.equal(barge,1)
  assert(!run(0,.3),'Queued audio leaked after interruption')
  mode('play')
  assert(run(0,.3))
  mode('stop')
  assert(!run(0,.3),'Stop command must silence the next render block')
  console.log('PASS  Audio gate '+sampleRate+' Hz, synthetic voice muted by '+Math.ceil(1000*(samples+128)/sampleRate)+' ms, stop muted next block')
}
