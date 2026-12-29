import {useReviews} from '../stores/reviews'
import {protect,usePreferences} from '../stores/preferences'
import {unclear,showHelp} from '../stores/desk'
import {create} from 'zustand'
import {read,save} from './data'
import {Sound,pcm16,type Frame} from './audio'
import {update} from '../stores/shell'
import type {Message} from './ws'

const base='http://127.0.0.1:8765/api/voice'
const headers={'X-Rexy':'voice','Content-Type':'application/octet-stream'}
export const greeting='Hello, I am Rexy. I am here for you.'
type Info={defaults?:Partial<Prefs>;decider_timeout_ms?:number;stt:string|null;providers:string[];preferred:string;reference:boolean;referencePath?:string;referenceNote?:string;browserInput:boolean;wake:boolean}
const defaults={decider:'heuristic',streaming:true,partials:true,muted:false,provider:'auto',input:'auto',rate:1,warmth:0,language:'en-US',voice:'',barge:true,sensitivity:50,wakeOn:false,allowBrowser:false}
type Prefs=typeof defaults
function preferences():Prefs{
  try{return {...defaults,...JSON.parse(read('voice')||'{}')}}catch{return defaults}
}
type Phase='idle'|'listening'|'thinking'|'speaking'
type View={warning:string;localInput:boolean;phase:Phase;line:string;note:string;level:number;wake:boolean;info:Info|null;wakeStatus:string;
  prefs:Prefs;first:number|null;stop:number|null;engine:string;script:string}
export const useVoice=create<View>(()=>({warning:'',localInput:true,phase:'idle',line:'',note:'',level:0,wake:false,info:null,
  wakeStatus:'Off',prefs:preferences(),first:null,stop:null,engine:'',script:''}))
const view=useVoice.getState, set=useVoice.setState
export function preference(patch:Partial<Prefs>){
  const prefs={...view().prefs,...patch}
  set({prefs})
  save('voice',JSON.stringify(prefs))
  voice.sync()
}

interface Recognition {
  continuous:boolean;interimResults:boolean;lang:string
  onresult:(event:{results:ArrayLike<{0:{transcript:string;confidence?:number};isFinal:boolean}>})=>void
  onend:()=>void;onerror:(event:{error:string})=>void
  start():void;stop():void;abort():void
}
type SpeechWindow=Window & {SpeechRecognition?:new()=>Recognition;webkitSpeechRecognition?:new()=>Recognition}
const speechWindow=window as SpeechWindow
export const Recognizer=speechWindow.SpeechRecognition||speechWindow.webkitSpeechRecognition
const wakePattern=/^(?:(?:hey|hi|hello)[, ]+)?(?:rexy|rexie|rexi|raxy|reksy|rex[ -]?e|rik[sx]ai|रेक्सी|रेक्सि)(?=$|[\s,.!?।])[, .!?।]*/i
const inputError='Allow the microphone in your browser and Windows settings.'
const inputMode=()=>offline&&view().prefs.input==='browser'?'auto':view().prefs.input
const opts=(info:Info|null)=>inputMode()==='whisper_local'||(inputMode()!=='browser'&&!!info?.stt)
let offline=true
export function blockCloudVoice(value:boolean){
  if(value===offline)return
  offline=value
  set({localInput:value})
  voice.inputPolicyChanged()
}
const canUseBrowser=()=>!offline&&!usePreferences.getState().localOnly&&view().prefs.allowBrowser&&view().info?.browserInput&&!!Recognizer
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
  private testingWake=false
  private playing=false
  private finished=false
  private browserBusy=false
  private browserQueue:string[]=[]
  private chain=Promise.resolve()
  private pulse=0
  private observed=0
  private endedAt=0
  private firstPartial=0
  private confidence?:number
  private cadence=0
  private interim=''
  private echoCheck=false
  private lastSpoken=''
  private utterance=''
  private drops=0
  private audioMarked=false
  private outputOnly=false
  private testingMic=false
  private peak=0
  private sound=new Sound(f=>this.frame(f),()=>this.next(),()=>this.fail(inputError),kind=>{
    set({warning:kind==='suspended'?'Audio suspended · click to resume':'Audio gap · check your microphone'})
    if(this.listening)this.drops++
    else this.feedback(kind)
  })
  private feedback(event:string,ms?:number){
    this.send({type:'voice_feedback',id:this.turn,event,ms})
  }
  private transcript(text:string,final=false){
    if(!final&&!view().prefs.partials)return
    if(this.standby&&!wakePattern.test(text))return
    if(!final&&!this.firstPartial)this.firstPartial=performance.now()
    const safe=protect(text).slice(0,1000)
    this.send({type:'transcript',text:safe,turn:this.epoch,final,confidence:this.confidence,
      wake_state:this.standby?'wake':'push'})
    if(!this.standby)set({line:safe})
  }
  resumeAudio(){void this.sound.init().catch(()=>set({warning:'Audio still paused'}))}
  async testMic(){
    this.stop('',false)
    const id=this.epoch
    this.testingMic=true
    this.peak=0
    set({note:'Listening… say a few words',warning:''})
    try{
      await this.sound.open()
      if(this.epoch!==id)return
      this.timer=window.setTimeout(()=>{
        this.stop(this.peak>.012?'Microphone signal detected':'No clear signal · check the input device',false)
        this.resumeWake()
      },2200)
    }catch{if(id===this.epoch)this.fail(inputError)}
  }
  repeat(){
    if(!this.lastSpoken){set({note:'No spoken reply in this session'});return}
    void this.play(this.lastSpoken)
  }
  forgetReplay(){this.lastSpoken=''}

  sync(){
    const {warmth,barge,sensitivity}=view().prefs
    this.sound.configure(warmth,barge,this.standby?sensitivity:50)
    if(this.turn&&(!barge||this.outputOnly))this.sound.release()
    if(this.turn&&barge&&!this.outputOnly&&!this.sound.mic)void this.monitor(this.turn)
  }
  private async monitor(id:number){
    try{
      const grant=await navigator.permissions.query({name:'microphone' as PermissionName})
      if(id!==this.turn||!view().prefs.barge||this.outputOnly)return
      if(grant.state!=='granted')return
      await this.sound.open()
    }catch{if(id===this.turn)set({note:'Mic unavailable · Esc to stop'})}
  }
  inputPolicyChanged(){
    if(offline&&this.recognition)this.stop('Browser recognition paused',false)
    this.resumeWake()
  }
  wakeSetting(enabled:boolean){
    this.stop('',false)
    preference({wakeOn:enabled})
    if(enabled)this.resumeWake()
    else set({wakeStatus:'Off'})
  }
  resumeWake(){
    const {prefs,info,phase,wake}=view()
    if(this.testingMic||!prefs.wakeOn||!info||document.hidden||phase!=='idle'||wake||this.listening||this.turn)return
    if(!info.wake||!opts(info)&&!canUseBrowser()){
      set({wakeStatus:'Paused · check speech input'})
      return
    }
    if(!navigator.userActivation?.hasBeenActive){
      set({wakeStatus:'Click to resume',note:'Click to resume wake listening'})
      return
    }
    void this.begin(true)
  }
  testWake(){
    this.stop('',false)
    this.testingWake=true
    void this.begin(true)
  }
  private endTest(result:string){
    this.stop('',false)
    set({wakeStatus:result})
    this.resumeWake()
  }
  connect(send:SocketSend){
    this.send=send
    void this.refresh()
  }
  disconnect(){
    this.send=()=>false
    this.stop('',false)
    set({info:null})
  }
  async refresh(){
    try{
      const response=await fetch(base,{cache:'no-store'})
      if(!response.ok)throw Error()
      const info:Info=await response.json()
      if(!view().info&&info.defaults){
        try{set({prefs:{...defaults,...info.defaults,...JSON.parse(read('voice')||'{}')}})}catch{set({prefs:{...defaults,...info.defaults}})}
      }
      set({info,...(view().info?.referencePath!==info.referencePath?{script:''}:{})})
    }catch{set({info:null})}
    this.resumeWake()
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
    clearInterval(this.cadence)
    this.interim=''
    this.outputOnly=this.testingMic=this.echoCheck=false
    this.epoch++
    this.turn=0
    this.receiving=this.listening=this.standby=this.playing=this.finished=false
    this.partial=false
    this.frames=[]
    this.loud=this.silent=this.pulse=0
    this.browserBusy=false
    this.browserQueue=[]
    this.chain=Promise.resolve()
    clearTimeout(this.timer);clearTimeout(this.deadline)
    this.request?.abort()
    const rec=this.recognition
    this.recognition=undefined
    rec?.abort()
    this.sound.stop()
  }
  stop(reason='',disableWake=true,bargeMs?:number){
    this.testingWake=false
    const start=performance.now(), wasPlaying=this.playing
    if(this.turn)this.feedback(reason==='Interrupted by voice'?'barge_in':'cancelled',bargeMs)
    if(this.drops&&this.listening)this.feedback('audio_drop')
    this.reset()
    this.sound.release()
    this.standby=false
    if(disableWake&&view().prefs.wakeOn)preference({wakeOn:false})
    this.send({type:'interrupt'})
    this.phase('idle')
    set({line:'',wake:false,wakeStatus:view().prefs.wakeOn?'Paused':'Off',note:reason,...(wasPlaying?{stop:Math.ceil(performance.now()-start)}:{})})
  }
  private fail(reason:string){this.stop(reason,false);set({wakeStatus:reason});showHelp('voice')}
  private idle(){
    if(this.turn)this.feedback('end')
    const wake=view().prefs.wakeOn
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
    if(usePreferences.getState().micOff){set({note:'Enable microphone in Permissions.'});return}
    if(!standby)update({chat:false})
    if(this.turn){
      this.feedback('cancelled')
      this.send({type:'interrupt'})
    }
    if(!standby)this.testingWake=false
    this.reset()
    const id=this.epoch
    const info=view().info
    if(!info)return this.fail('Waiting for voice server. Retry shortly.')
    if(!opts(info)&&(inputMode()==='faster_whisper'||!canUseBrowser())){
      this.fail('Choose speech input in Settings → Voice.')
      update({panel:'settings'})
      return
    }
    this.observed=performance.now()
    this.firstPartial=this.endedAt=this.drops=0
    this.confidence=undefined
    this.standby=standby
    this.sync()
    this.handsFree=handsFree
    this.listening=true
    this.phase(standby?'idle':'listening')
    set({line:'',note:standby?'Wake on · Say “Rexy”':'',wake:standby||view().wake})
    try{
      await this.sound.open()
      if(id!==this.epoch||!this.listening)return
      if(standby){
        if(this.testingWake){
          set({wakeStatus:'Test · say “Rexy” now'})
          this.deadline=window.setTimeout(()=>this.endTest('Test timed out · try again'),12000)
        }else if(!view().wakeStatus.startsWith('Test passed'))set({wakeStatus:'Listening for “Rexy”'})
      }
      if(!opts(info))this.browserInput(id)
      if(!standby)this.timer=window.setTimeout(()=>this.release(),20000)
      this.cadence=window.setInterval(()=>{
        if(!view().prefs.partials||!this.listening||this.epoch!==id)return
        if(this.recognition){
          if(this.interim)this.transcript(this.interim)
        }else if(!this.partial&&this.loud>=5&&this.frames.length>=10){
          this.partial=true
          void this.transcribe(true).then(text=>{
            if(this.epoch===id&&this.listening&&text)this.transcript(text)
          }).catch(()=>{}).finally(()=>{if(this.epoch===id)this.partial=false})
        }
      },200)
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
      this.interim=text
      this.confidence=results[results.length-1]?.[0].confidence||undefined
      if(!this.standby&&view().prefs.partials)set({line:protect(text)})
      if(this.standby&&results[results.length-1].isFinal){
        const score=results[results.length-1][0].confidence
        const threshold=.72-view().prefs.sensitivity*.004
        this.recognition=undefined
        rec.abort()
        this.accept(score&&score<threshold?'':text)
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
    if(this.testingMic){this.peak=Math.max(this.peak,f.level);return}
    if(this.playing&&f.barge&&view().prefs.barge){
      if(useReviews.getState().queue.length){window.dispatchEvent(new Event('rexy-stop'));return}
      this.stop('Interrupted by voice',false,f.bargeMs)
      if(opts(view().info)||canUseBrowser()){
        void this.begin(false,true)
        this.echoCheck=true
        this.frames=f.leading||[]
        this.loud=this.frames.length
        set({note:'Interrupted by voice · Listening…'})
      }
      return
    }
    const now=performance.now()
    if(this.playing&&f.audio>.0003)this.markAudio()
    if(this.playing||this.listening&&!this.standby){
      const amplitude=this.playing?Math.max(f.audio*5,Math.max(0,(this.pulse-now)/200)):f.level*6
      if(Math.abs(view().level-amplitude)>.035)set({level:Math.min(1,amplitude)})
    }
    if(!this.listening||!f.pcm)return
    if(f.active){
      if(this.standby&&!this.loud)this.observed=performance.now()
      this.loud++;this.silent=0
    }else this.silent++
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
    }
  }
  private async transcribe(partial=false){
    const language=view().prefs.language.slice(0,2)
    const request=this.request=new AbortController()
    const res=await fetch(base+'/stt?language='+language+'&mode='+encodeURIComponent(inputMode())+'&partial='+partial,{headers,method:'POST',signal:this.request.signal,
      body:pcm16(this.frames,this.sound.rate)})
    if(!res.ok)throw Error('Local STT failed. Check Settings → Voice.')
    const data=await res.json()
    if(!request.signal.aborted&&typeof data.confidence==='number')this.confidence=data.confidence
    return String(data.text)
  }
  release(){
    if(!this.listening)return
    this.listening=false
    clearTimeout(this.timer)
    if(!this.standby)this.phase('thinking')
    this.started=this.endedAt=performance.now()
    clearInterval(this.cadence)
    const id=this.epoch
    if(this.recognition){
      this.recognition.stop()
      this.timer=window.setTimeout(()=>{if(id===this.epoch&&this.recognition)this.accept(this.interim)},2400)
    }else if(this.loud<4||this.frames.length<6)this.accept('')
    else{
      this.request?.abort()
      void this.transcribe().then(text=>{if(this.epoch===id)this.accept(text)})
        .catch(e=>{if(this.epoch===id)this.fail(message(e))})
    }
  }
  private accept(text:string){
    text=text.trim().slice(0,1000)
    if(!this.endedAt)this.started=this.endedAt=performance.now()
    const raw=text
    if(text)this.transcript(text,true)
    if(this.standby){
      if(this.testingWake){
        this.endTest(wakePattern.test(text)?'Test passed · Rexy detected':'No match · try “Rexy” again')
        return
      }
      if(!wakePattern.test(text)){this.idle();return}
      set({wakeStatus:'Rexy detected'})
      text=text.replace(wakePattern,'')
      update({chat:false})
      this.phase('listening')
      if(!text){void this.begin(false,true);return}
    }
    if(!text){unclear();this.idle();set({line:'',note:'No speech detected · Try again'});return}
    if(/^(?:stop|cancel|abort)[.!।\s]*$/i.test(text.replace(wakePattern,''))){
      window.dispatchEvent(new Event('rexy-voice-stop'));return
    }
    if(this.echoCheck){
      const clean=(s:string)=>s.toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim()
      const heard=clean(text)
      if(heard.length>=8&&(' '+clean(this.lastSpoken)+' ').includes(' '+heard+' ')){
        this.idle()
        set({line:'',note:'Playback echo ignored · hold Space to repeat'})
        return
      }
    }
    if(this.listening)this.started=performance.now()
    this.submit(protect(text),false,'voice_preview',protect(raw))
  }
  async play(text:string,notice=false){
    if(view().prefs.muted){set({note:'Voice output muted'});return}
    this.stop('',false)
    const id=this.epoch
    this.started=performance.now()
    try{
      await this.sound.init()
      if(id===this.epoch)this.submit(text.slice(0,1000),true,notice?'mode_notice':'read_aloud')
    }catch{this.fail('Audio unavailable. Check Voice settings.')}
  }
  async test(outputOnly=false){
    if(view().prefs.muted){set({note:'Voice output muted'});return}
    this.stop('',false)
    const id=this.epoch
    this.started=performance.now()
    try{
      await this.sound.init()
      if(id!==this.epoch)return
      this.submit(greeting,true,'voice_preview',greeting,outputOnly)
    }catch{this.fail('Audio unavailable. Open the local URL in Chrome or Edge.')}
  }
  private submit(text:string,preview:boolean,kind='voice_preview',raw=text,outputOnly=false){
    const wake_state=this.standby?'wake':'push'
    const observation={elapsed:performance.now()-this.observed,endpoint:this.endedAt-this.observed,
      partial:this.firstPartial?this.firstPartial-this.observed:null,confidence:this.confidence,drops:this.drops}
    this.reset()
    this.outputOnly=outputOnly
    this.utterance=preview&&kind==='mode_notice'?'':text
    const {prefs,script}=view()
    this.turn=this.epoch
    this.sync()
    this.phase('thinking')
    set({line:text,note:'',first:null,engine:'',stop:null})
    this.send({type:'voice_options',id:this.turn,provider:prefs.provider,rate:prefs.rate,script,client_stream:true,streaming:prefs.streaming,muted:prefs.muted,feedback:true})
    if(!this.send(preview?{type:kind,text}:{type:'user_message',text:raw,mode:'voice',decider:prefs.decider,wake_state,observation})){
      this.fail('Voice socket disconnected.')
      return
    }
    if(!preview)this.append({role:'user',text})
    this.deadline=window.setTimeout(()=>this.fail('Voice timed out · Try Piper or browser.'),180000)
  }
  append: (m:Message)=>void=()=>{}
  private tokens=''
  receive(m:Record<string,unknown>){
    if(m.type==='transcript'){
      if(m.turn===this.epoch&&m.partial&&this.listening&&m.addressed){
        set({line:String(m.text),note:m.early?'Thinking early…':'Listening…'})
      }
      return
    }
    if(!this.turn)return
    if(m.type==='voice_start'){this.receiving=m.id===this.turn;this.tokens='';return}
    if(!this.receiving)return
    if(m.type==='state'&&m.orb==='thinking'&&!this.playing)this.phase('thinking')
    if(m.type==='token'){this.tokens+=String(m.text);set({line:this.tokens})}
    if(m.type==='message'&&m.final){
      this.utterance=String(m.text)
      if(this.playing)this.lastSpoken=this.utterance
      set({line:this.utterance})
    }
    if(m.type==='voice_provider'||m.type==='error')set({note:String(m.message)})
    const id=this.turn
    if(m.type==='tts_chunk'){
      this.chain=this.chain.then(async()=>{
        if(id===this.turn&&await this.sound.enqueue(String(m.audio_b64))&&id===this.turn)this.onPlay()
      }).catch(()=>{if(id===this.turn)this.fail('Audio decoding failed.')})
    }
    if(m.type==='voice_sentence'){
      this.chain=this.chain.then(()=>{
        if(id!==this.turn)return
        this.browserQueue.push(String(m.text))
        this.next()
      })
    }
    if(m.type==='voice_end'){
      this.chain=this.chain.then(()=>{
        if(id!==this.turn)return
        this.browserQueue.push(...m.browser as string[])
        this.finished=true
        this.next()
      })
    }
  }
  private onPlay(){
    if(this.playing)return
    this.audioMarked=false
    this.playing=true
    if(this.utterance)this.lastSpoken=this.utterance
    this.sound.arm()
    this.phase('speaking')
  }
  private markAudio(){
    if(this.audioMarked)return
    this.audioMarked=true
    this.feedback('audio_start')
    set({first:Math.round(performance.now()-this.started)})
  }
  private next(){
    if(this.browserBusy||this.sound.pending)return
    const text=this.browserQueue.shift()
    if(!text){
      if(!this.finished)return
      this.idle()
      if(!view().prefs.wakeOn)this.timer=window.setTimeout(()=>set({line:'',note:''}),6000)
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
    item.onstart=()=>{if(id===this.turn){this.pulse=performance.now()+170;this.onPlay();this.markAudio()}}
    item.onboundary=()=>{if(id===this.turn)this.pulse=performance.now()+150}
    item.onend=()=>{if(id===this.turn){this.browserBusy=false;this.next()}}
    item.onerror=()=>{if(id===this.turn)this.fail('Windows speech failed. Try another voice or Piper.')}
    this.browserBusy=true
    synth.speak(item)
  }
}

export const voice=new Voice()
window.speechSynthesis?.getVoices()
document.addEventListener('visibilitychange',()=>{
  if(document.hidden&&(view().wake||view().phase!=='idle'))voice.stop('Voice paused while hidden',false)
  else if(!document.hidden)voice.resumeWake()
})

function unlock(){
  if(view().wakeStatus==='Click to resume')voice.resumeWake()
}
window.addEventListener('click',unlock,true)
window.addEventListener('keydown',unlock,true)
