import {usePreferences} from '../stores/preferences'
import {useEffect,useState} from 'react'
import {AudioLines,Play,Square} from 'lucide-react'
import {Button} from '../components/ui/button'
import {api} from "../lib/ws"
import {Recognizer,preference,useVoice,voice} from '../lib/voice'
import './voice.css'

const providers={auto:'Automatic',f5tts:'F5 · Reference',kokoro:'Kokoro · Heart',piper:'Piper · Lessac',browser:'Windows / browser'}
export function VoiceSettings(){
  const {info,prefs,phase,wakeStatus,note,first,stop,engine,script,localInput}=useVoice()
  const [file,setFile]=useState<File>()
  const [status,setStatus]=useState('')
  const [voices,list]=useState<SpeechSynthesisVoice[]>([])
  const [saving,busy]=useState(false)
  useEffect(()=>{
    void voice.refresh()
    const synth=window.speechSynthesis
    const refresh=()=>list(synth?.getVoices().filter(v=>v.localService)||[])
    refresh()
    synth?.addEventListener('voiceschanged',refresh)
    return ()=>synth?.removeEventListener('voiceschanged',refresh)
  },[])
  const localOnly=usePreferences(s=>s.localOnly)||localInput
  const browser=!localOnly&&!!info?.browserInput&&!!Recognizer
  const onlineInput=browser&&prefs.allowBrowser
  const inputChange=(patch:Parameters<typeof preference>[0])=>{
    voice.stop('',false);preference(patch);voice.resumeWake()
  }
  const input=localOnly&&prefs.input==='browser'?'auto':prefs.input
  const needBrowser=input==='browser'||input==='auto'&&!info?.stt
  const missing=input==='faster_whisper'&&!info?.stt
  const active=phase!=='idle'
  const output=prefs.provider==='auto'?info?.preferred:prefs.provider
  const useSample=output==='f5tts'||output==='auto'
  const unavailable=!info?.wake||missing||needBrowser&&!onlineInput
  const testing=wakeStatus.startsWith('Test ·')
  return <section className="voicebox"  aria-label="Voice settings">
    <header><AudioLines size={18}/><strong>Voice</strong>
      <span>{input==='whisper_local'?'Loopback':missing?'Install Whisper':!needBrowser?'Whisper · '+info?.stt:onlineInput?'Browser input':'Input off'}</span>
    </header>
    <div className="voice-row">
      <label>Speech input
        <select value={input} onChange={e=>{inputChange({input:e.target.value})}}>
          <option value="auto">Auto · local first</option>
          <option value="faster_whisper">Faster Whisper</option>
          <option value="whisper_local">Whisper · loopback</option><option value="browser" disabled={!browser}>Browser</option>
        </select>
      </label>
      <label>Language
        <select value={prefs.language} onChange={e=>{inputChange({language:e.target.value})}}>
          <option value="en-US">English (US)</option><option value="en-IN">English (India)</option>
          <option value="hi-IN">हिन्दी</option><option value="mr-IN">मराठी</option>
        </select>
      </label>
    </div>
    {input==='whisper_local'&&<p>Start a local Whisper listener at the address configured in WHISPER_LOCAL_URL.</p>}
    {missing&&<p>Install the local Whisper model from the voice guide.</p>}
    {needBrowser&&<aside>
      {browser?<label className="check"><input type="checkbox" checked={onlineInput}
        onChange={e=>{inputChange({allowBrowser:e.target.checked})}}/>
        Allow browser recognition on this device. Audio may go to the browser vendor.</label>:
        localOnly?'Offline input uses local speech recognition.':'Browser recognition is unavailable or disabled.'}
      <p>For offline speech, install Whisper using the voice guide.</p>
    </aside>}
    <p>Hold Space outside text fields to talk. Release to send or press Esc to stop.</p>
    <label className="check"><input type="checkbox" checked={prefs.wakeOn}
      disabled={unavailable&&!prefs.wakeOn}
      onChange={e=>voice.wakeSetting(e.target.checked)}/>
      Listen for “Rexy” while this tab is visible</label>
    <label>Wake sensitivity · {prefs.sensitivity}%
      <input aria-label="Wake sensitivity" type="range" min="0" max="100" step="5" value={prefs.sensitivity}
        onChange={e=>preference({sensitivity:+e.target.value})}/>
    </label>
    <div className="wake-test"><Button type="button" variant="outline" disabled={unavailable}
        onClick={()=>testing?voice.wakeSetting(prefs.wakeOn):voice.testWake()}>{testing?'End test':'Test wake word'}</Button>
      <span role="status">{unavailable?'Input unavailable':wakeStatus}</span></div>
    <label className="check"><input type="checkbox" checked={prefs.barge} onChange={e=>preference({barge:e.target.checked})}/>
      Barge-in · speak to interrupt playback</label>
    <label className="check"><input type="checkbox" checked={prefs.partials} onChange={e=>preference({partials:e.target.checked})}/>Live partial transcripts and early planning</label>
    <label>Decision layer<select value={prefs.decider} onChange={e=>preference({decider:e.target.value})}>
      <option value="heuristic">Local rules</option><option value="fast_model">Fast local model · {info?.decider_timeout_ms??1500} ms limit</option>
    </select></label>
    <Button type="button" variant="outline" disabled={active} onClick={()=>void voice.testMic()}>Test microphone</Button>
    <hr/>
    <label className="check"><input type="checkbox" checked={prefs.streaming} onChange={e=>preference({streaming:e.target.checked})}/>Stream voice by sentence</label>
    <label className="check"><input type="checkbox" checked={prefs.muted} onChange={e=>{
      preference({muted:e.target.checked})
      if(e.target.checked&&phase==='speaking')voice.stop('Voice muted',false)
    }}/>Mute Rexy</label>
    <label>Voice output
      <select value={prefs.provider} onChange={e=>preference({provider:e.target.value})}>
        {Object.entries(providers).map(([id,title])=><option key={id} value={id}>
          {title}{id!=='auto'&&!info?.providers.includes(id)?' · install required':''}
        </option>)}
      </select>
    </label>
    {(prefs.provider==='browser'||prefs.provider==='auto')&&<label>Local browser voice
      <select value={prefs.voice} onChange={e=>preference({voice:e.target.value})}>
        <option value="">Prefer female · match language</option>
        {voices.map(v=><option key={v.voiceURI} value={v.voiceURI}>{v.name}</option>)}
      </select>
    </label>}
    <div className="voice-row">
      <label>Rate · {prefs.rate.toFixed(2)}×
        <input type="range" min=".75" max="1.3" step=".05" value={prefs.rate} onChange={e=>preference({rate:+e.target.value})}/>
      </label>
      <label>Warmth · {prefs.warmth.toFixed(1)}
        <input type="range" min="-1" max="1" step=".1" value={prefs.warmth} onChange={e=>preference({warmth:+e.target.value})}/>
      </label>
    </div>
    <aside className="sample-info">
      <strong>Voice sample {info?.reference?'· Ready':''}</strong>
      {!info&&<p>Waiting for the local voice service.</p>}
      {info?.referencePath&&<code>{info.referencePath}</code>}
      {info?.referenceNote&&<p>{info.referenceNote}</p>}
      {info?.reference&&(info.providers.includes('f5tts')?
        <>{useSample?<p>{info.stt||script.trim()?'F5 will try this sample for preview and replies. Check the provider below after playback.':'Add the sample transcript below to enable F5.'}</p>:
          <Button type="button" variant="outline" disabled={active} onClick={()=>preference({provider:'f5tts'})}>Use F5 for preview and replies</Button>}</>:
        <p>Install F5 to clone this recording. Preview uses a preset.</p>)}
    </aside>
    <Button type="button" onClick={()=>active?voice.stop():void voice.test()}>
      {active?<><Square size={15}/>Stop</>:<><Play size={15}/>Test TTS</>}
    </Button>
    <p>{prefs.barge?'Allow the microphone to interrupt playback by voice.':'Barge-in is off.'} Esc always stops playback.</p>
    <output aria-live="polite">{note} {engine}{first!==null&&<b className={first>2000?'late':''}> · {first} ms to audio</b>}
      {stop!==null&&' · '+stop+' ms cancel call'}</output>
    <details>
      <summary>{info?.reference?'Sample transcript & WAV upload':'Add a voice reference'}</summary>
      <p>Only use a voice you have permission to clone. Choose 3–30 seconds of clean mono PCM WAV, 16-bit, 16–24 kHz. Saving replaces assets/voice/reference.wav.</p>
      <input aria-label="Reference WAV" type="file" accept=".wav,audio/wav" onChange={e=>{setFile(e.target.files?.[0]);setStatus('')}}/>
      <Button type="button" variant="outline" disabled={!file||saving||active} onClick={async()=>{
        if(!file||!confirm("Approve saving this voice sample as assets/voice/reference.wav? This replaces the current sample."))return
        busy(true)
        try{await voice.upload(file);setStatus('Saved locally.');void api("permissions/files/used","POST",{}).catch(()=>{});setFile(undefined)}
        catch(e){setStatus(e instanceof Error?e.message:'Upload failed.')}
        finally{busy(false)}
      }}>Save reference</Button>
      <p role="status">{status}</p>
      {info?.reference&&<label>Words in the sample · optional with Whisper
        <textarea rows={2} maxLength={600} value={script} onChange={e=>useVoice.setState({script:e.target.value})}/>
      </label>}
      <p>Only F5 clones the sample. {info?.providers.includes('f5tts')?'Choose F5 or Automatic, then Test TTS.':'Install F5 to clone. Other voices use presets.'}</p>
    </details>
  </section>
}
