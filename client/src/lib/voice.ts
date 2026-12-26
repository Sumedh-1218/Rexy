import {create} from 'zustand'
import {read,save} from './data'
import {Sound,pcm16,type Frame} from './audio'
import {update} from '../stores/shell'
import type {Message} from './ws'

const base='http://127.0.0.1:8765/api/voice'
const headers={'X-Rexy':'voice','Content-Type':'application/octet-stream'}
export const greeting='Hello, I am Rexy. I am here for you.'
type Info={stt:string|null;providers:string[];preferred:string;reference:boolean;browserInput:boolean;wake:boolean}
const defaults={provider:'auto',input:'auto',rate:1,warmth:0,language:'en-US',voice:''}
type Prefs=typeof defaults
function preferences():Prefs{
  try{return {...defaults,...JSON.parse(read('voice')||'{}')}}catch{return defaults}
}
type Phase='idle'|'listening'|'thinking'|'speaking'
type View={phase:Phase;line:string;note:string;level:number;wake:boolean;info:Info|null;onlineInput:boolean;
  prefs:Prefs;first:number|null;stop:number|null;engine:string;script:string}
export const useVoice=create<View>(()=>({phase:'idle',line:'',note:'',level:0,wake:false,info:null,
  onlineInput:false,prefs:preferences(),first:null,stop:null,engine:'',script:''}))
const view=useVoice.getState, set=useVoice.setState
export function preference(patch:Partial<Prefs>){
  const prefs={...view().prefs,...patch}
  set({prefs})
  save('voice',JSON.stringify(prefs))
}

interface Recognition {
  continuous:boolean;interimResults:boolean;lang:string
  onresult:(event:{results:ArrayLike<{0:{transcript:string};isFinal:boolean}>})=>void
  onend:()=>void;onerror:(event:{error:string})=>void
  start():void;stop():void;abort():void
}
type SpeechWindow=Window & {SpeechRecognition?:new()=>Recognition;webkitSpeechRecognition?:new()=>Recognition}
const speechWindow=window as SpeechWindow
export const Recognizer=speechWindow.SpeechRecognition||speechWindow.webkitSpeechRecognition
const wakePattern=/^(?:(?:hey|hi|hello)[, ]+)?(?:rexy|rexie|rexi|reksy|rex[ -]?e|rik[sx]ai|रेक्सी|रेक्सि)(?=$|[\s,.!?।])[, .!?।]*/i
const inputError='Allow the microphone in your browser and Windows settings.'
const opts=(info:Info|null)=>view().prefs.input!=='browser'&&info?.stt
const canUseBrowser=()=>view().onlineInput&&view().info?.browserInput&&!!Recognizer
const message=(e:unknown)=>e instanceof Error?e.message:'Voice unavailable'
type SocketSend=(data:object)=>boolean

class Voice {
  private send:SocketSend=()=>false
  private epoch=0
  private turn=0
  private receiving=false
  private listening=false
  private standby=false
  private handsFree=false
  private frames:Float32Array[]=[]
  private loud=0
  private silent=0
  private partial=false
  private request?:AbortController
  private recognition?:Recognition
  private timer=0
  private deadline=0
  private started=0
  private playing=false
  private finished=false
  private browserQueue:string[]=[]
  private chain=Promise.resolve()
  private pulse=0
  private sound=new Sound(f=>this.frame(f),()=>this.next(),()=>this.fail(inputError))

  connect(send:SocketSend){
    this.send=send
    void this.refresh()
  }
  disconnect(){
    this.send=()=>false
    this.stop()
    set({info:null,onlineInput:false})
  }
  async refresh(){
    try{
      const response=await fetch(base,{cache:'no-store'})
      if(!response.ok)throw Error()
      const info:Info=await response.json()
      set({info})
    }catch{set({info:null})}
  }
  async upload(file:File){
    if(file.size>1500000)throw Error('Choose a WAV smaller than 1.5 MB.')
    const res=await fetch(base+'/reference',{method:'PUT',body:file,headers})
    const body=await res.json()
    if(!res.ok)throw Error(body.detail||'Cannot save voice sample.')
    set({info:body,script:'',note:'Reference saved on this PC.'})
  }
  private phase(phase:Phase){
    set({phase,level:0})
    update({preview:phase})
  }
  private reset(){
    this.epoch++
    this.turn=0
    this.receiving=this.listening=this.standby=this.playing=this.finished=false
    this.partial=false
    this.frames=[]
    this.loud=this.silent=this.pulse=0
    this.browserQueue=[]
    this.chain=Promise.resolve()
    clearTimeout(this.timer);clearTimeout(this.deadline)
    this.request?.abort()
    const rec=this.recognition
    this.recognition=undefined
    rec?.abort()
    this.sound.stop()
  }
  stop(reason=''){
    const start=performance.now(), wasPlaying=this.playing
    this.reset()
    this.sound.release()
    this.send({type:'interrupt'})
    this.phase('idle')
    set({line:'',wake:false,note:reason,...(wasPlaying?{stop:Math.ceil(performance.now()-start)}:{})})
  }
  private fail(reason:string){this.stop(reason)}
  private idle(){
    const {wake}=view()
    this.reset()
    this.phase('idle')
    if(wake)this.timer=window.setTimeout(()=>void this.begin(true),350)
    else this.sound.release()
  }
  toggle(){
    if(view().phase==='listening')this.release()
    else if(view().phase!=='idle')this.stop()
    else void this.begin(false,true)
  }
  async begin(standby=false,handsFree=false){
    if(!standby)update({chat:false})
    if(this.turn)this.send({type:'interrupt'})
    this.reset()
    const id=this.epoch
    const info=view().info
    if(!info)return this.fail('Waiting for voice server. Retry shortly.')
    if(!opts(info)&&!canUseBrowser()){
      this.fail('Choose speech input in Settings → Voice.')
      update({panel:'settings'})
      return
    }
    this.standby=standby
    this.handsFree=handsFree
    this.listening=true
    this.phase(standby?'idle':'listening')
    set({line:'',note:standby?'Wake on · Say “Rexy”':'',wake:standby||view().wake})
    try{
      await this.sound.open()
      if(id!==this.epoch||!this.listening)return
      if(!opts(info))this.browserInput(id)
      if(!standby)this.timer=window.setTimeout(()=>this.release(),20000)
    }catch{if(id===this.epoch)this.fail(inputError)}
  }
  private browserInput(id:number){
    const rec=this.recognition=new Recognizer!()
    rec.lang=view().prefs.language
    rec.continuous=true
    rec.interimResults=true
    let text=''
    const current=()=>this.recognition===rec&&id===this.epoch
    rec.onresult=e=>{
      if(!current())return
      const results=Array.from(e.results)
      text=results.map(r=>r[0].transcript).join(' ').trim()
      if(!this.standby)set({line:text})
      if(this.standby&&results[results.length-1].isFinal){
        this.recognition=undefined
        rec.abort()
        this.accept(text)
      }
    }
    rec.onerror=e=>{
      if(!current()||e.error==='aborted')return
      if(e.error==='no-speech'&&this.standby)return
      this.fail('Browser speech: '+e.error+'. Try local Whisper.')
    }
    rec.onend=()=>{
      if(!current())return
      this.recognition=undefined
      if(this.standby&&!text){this.idle();return}
      this.accept(text)
    }
    rec.start()
  }
  private frame(f:Frame){
    if(this.playing&&f.barge){
      this.stop('Interrupted by voice')
      return
    }
    const now=performance.now()
    if(this.playing||this.listening&&!this.standby){
      const amplitude=this.playing?Math.max(f.audio*5,Math.max(0,(this.pulse-now)/200)):f.level*6
      if(Math.abs(view().level-amplitude)>.035)set({level:Math.min(1,amplitude)})
    }
    if(!this.listening||!f.pcm)return
    if(f.active){this.loud++;this.silent=0}else this.silent++
    if(this.standby&&this.loud===4&&view().phase==='idle'){
      this.phase('listening')
      set({note:'Checking wake phrase…'})
    }
    if(this.recognition){
      if(!this.standby&&this.handsFree&&this.loud>=4&&this.silent>32)this.release()
      return
    }
    if(!opts(view().info))return
    this.frames.push(f.pcm)
    if(this.standby&&!this.loud&&this.frames.length>12)this.frames.shift()
    const count=this.frames.length
    if(((this.standby||this.handsFree)&&this.loud>0&&this.silent>30)||count>=1000){
      this.release()
    }else if(!this.standby&&this.loud>5&&count%42===0&&!this.partial){
      const id=this.epoch
      this.partial=true
      void this.transcribe().then(text=>{if(this.epoch===id&&this.listening)set({line:text})})
        .catch(()=>{}).finally(()=>{if(this.epoch===id)this.partial=false})
    }
  }
  private async transcribe(){
    const language=view().prefs.language.slice(0,2)
    this.request=new AbortController()
    const res=await fetch(base+'/stt?language='+language,{headers,method:'POST',signal:this.request.signal,
      body:pcm16(this.frames,this.sound.rate)})
    if(!res.ok)throw Error('Local STT failed. Check Settings → Voice.')
    return String((await res.json()).text)
  }
  release(){
    if(!this.listening)return
    this.listening=false
    clearTimeout(this.timer)
    if(!this.standby)this.phase('thinking')
    this.started=performance.now()
    const id=this.epoch
    if(this.recognition){
      this.recognition.stop()
      this.timer=window.setTimeout(()=>{if(id===this.epoch&&this.recognition)this.accept(view().line)},2400)
    }else if(this.loud<4||this.frames.length<6)this.accept('')
    else{
      this.request?.abort()
      void this.transcribe().then(text=>{if(this.epoch===id)this.accept(text)})
        .catch(e=>{if(this.epoch===id)this.fail(message(e))})
    }
  }
  private accept(text:string){
    text=text.trim().slice(0,1000)
    if(this.standby){
      if(!wakePattern.test(text)){this.idle();return}
      text=text.replace(wakePattern,'')
      update({chat:false})
      this.phase('listening')
      if(!text){void this.begin(false,true);return}
    }
    if(!text){this.idle();set({line:'',note:'No speech detected · Try again'});return}
    if(this.listening)this.started=performance.now()
    this.submit(text,false)
  }
  async test(){
    this.stop()
    const id=this.epoch
    this.started=performance.now()
    try{
      await this.sound.init()
      if(id!==this.epoch)return
      void this.sound.open().catch(()=>{if(this.turn)set({note:'Mic unavailable · Esc to stop'})})
      this.submit(greeting,true)
    }catch{this.fail('Audio unavailable. Open the local URL in Chrome or Edge.')}
  }
  private submit(text:string,preview:boolean){
    this.reset()
    const {prefs,script}=view()
    this.turn=this.epoch
    this.phase('thinking')
    set({line:text,note:'',first:null,engine:'',stop:null})
    this.send({type:'voice_options',id:this.turn,provider:prefs.provider,rate:prefs.rate,script})
    if(!this.send(preview?{type:'voice_preview'}:{type:'user_message',text,mode:'voice',conversation_id:1})){
      this.fail('Voice socket disconnected.')
      return
    }
    if(!preview)this.append({role:'user',text})
    this.deadline=window.setTimeout(()=>this.fail('Voice timed out · Try Piper or browser.'),180000)
  }
  append: (m:Message)=>void=()=>{}
  private tokens=''
  receive(m:Record<string,unknown>){
    if(!this.turn)return
    if(m.type==='voice_start'){this.receiving=m.id===this.turn;this.tokens='';return}
    if(!this.receiving)return
    if(m.type==='state'&&m.orb==='thinking'&&!this.playing)this.phase('thinking')
    if(m.type==='token'){this.tokens+=String(m.text);set({line:this.tokens})}
    if(m.type==='message'&&m.final){
      this.append({role:'assistant',text:String(m.text)})
      set({line:String(m.text)})
    }
    if(m.type==='mode_changed'||m.type==='error')set({note:String(m.message)})
    const id=this.turn
    if(m.type==='tts_chunk'){
      this.chain=this.chain.then(async()=>{
        if(id===this.turn&&await this.sound.enqueue(String(m.audio_b64))&&id===this.turn)this.onPlay()
      }).catch(()=>{if(id===this.turn)this.fail('Audio decoding failed.')})
    }
    if(m.type==='voice_end'){
      this.chain=this.chain.then(()=>{
        if(id!==this.turn)return
        this.browserQueue=m.browser as string[]
        this.finished=true
        this.next()
      })
    }
  }
  private onPlay(){
    if(this.playing)return
    this.playing=true
    this.sound.arm()
    this.phase('speaking')
    set({first:Math.round(performance.now()-this.started)})
  }
  private next(){
    if(!this.finished||this.sound.pending)return
    const text=this.browserQueue.shift()
    if(!text){
      this.idle()
      if(!view().wake)this.timer=window.setTimeout(()=>set({line:'',note:''}),6000)
      return
    }
    const synth=window.speechSynthesis
    const {prefs}=view()
    const voices=synth?.getVoices().filter(v=>v.localService)||[]
    const local=voices.filter(v=>v.lang.slice(0,2)===prefs.language.slice(0,2))
    const selected=voices.find(v=>v.voiceURI===prefs.voice)||local.find(v=>/zira|aria|jenny|hazel|samantha|female|heera|kalpana|susan/i.test(v.name))||local[0]||voices[0]
    if(!selected)return this.fail('Install a Windows speech voice or Piper.')
    const item=new SpeechSynthesisUtterance(text)
    const id=this.turn
    item.voice=selected
    item.lang=selected.lang
    item.rate=prefs.rate
    item.pitch=1-prefs.warmth*.15
    set({engine:selected.name})
    item.onstart=()=>{if(id===this.turn){this.pulse=performance.now()+170;this.onPlay()}}
    item.onboundary=()=>{if(id===this.turn)this.pulse=performance.now()+150}
    item.onend=()=>{if(id===this.turn)this.next()}
    item.onerror=()=>{if(id===this.turn)this.fail('Windows speech failed. Try another voice or Piper.')}
    synth.speak(item)
  }
}

export const voice=new Voice()
window.speechSynthesis?.getVoices()
document.addEventListener('visibilitychange',()=>{
  if(document.hidden&&(view().wake||view().phase!=='idle'))voice.stop('Voice paused while hidden')
})
