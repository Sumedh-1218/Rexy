import {useEffect,useState} from 'react'
import {AudioLines,Play,Square} from 'lucide-react'
import {Button} from '../components/ui/button'
import {Recognizer,preference,useVoice,voice} from '../lib/voice'
import './voice.css'

const providers={auto:'Automatic',f5tts:'F5 · Reference',kokoro:'Kokoro · Heart',piper:'Piper · Lessac',browser:'Windows / browser'}
export function VoiceSettings(){
  const {info,prefs,phase,wake,note,first,stop,engine,onlineInput,script}=useVoice()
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
  const browser=!!info?.browserInput&&!!Recognizer
  const needBrowser=!info?.stt||prefs.input==='browser'
  const active=phase!=='idle'
  return <section className="voicebox" aria-label="Voice settings">
    <header><AudioLines size={18}/><strong>Voice</strong>
      <span>{!needBrowser?'Whisper · '+info?.stt:onlineInput?'Browser input':'Input off'}</span>
    </header>
    <div className="voice-row">
      <label>Speech input
        <select value={prefs.input} onChange={e=>{voice.stop();preference({input:e.target.value})}}>
          <option value="auto">Local first</option><option value="browser" disabled={!browser}>Browser</option>
        </select>
      </label>
      <label>Language
        <select value={prefs.language} onChange={e=>{voice.stop();preference({language:e.target.value})}}>
          <option value="en-US">English (US)</option><option value="en-IN">English (India)</option>
          <option value="hi-IN">हिन्दी</option><option value="mr-IN">मराठी</option>
        </select>
      </label>
    </div>
    {needBrowser&&<aside>
      {browser?<label className="check"><input type="checkbox" checked={onlineInput}
        onChange={e=>{voice.stop();useVoice.setState({onlineInput:e.target.checked})}}/>
        Allow browser recognition this session. It may send audio to the browser vendor.</label>:
        'Browser recognition is unavailable or disabled.'}
      <p>For offline speech, install Whisper using the voice guide.</p>
    </aside>}
    <label className="check"><input type="checkbox" checked={wake}
      disabled={!info?.wake||(needBrowser&&!onlineInput)}
      onChange={e=>e.target.checked?void voice.begin(true):voice.stop()}/>
      Listen for “Rexy” while this tab is visible</label>
    <hr/>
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
      <label>Warmth · browser
        <input type="range" min="-1" max="1" step=".1" value={prefs.warmth} onChange={e=>preference({warmth:+e.target.value})}/>
      </label>
    </div>
    <Button type="button" onClick={()=>active?voice.stop():void voice.test()}>
      {active?<><Square size={15}/>Stop</>:<><Play size={15}/>Test voice</>}
    </Button>
    <p>Test uses the mic for interruption. Esc always stops playback.</p>
    <output aria-live="polite">{note} {engine}{first!==null&&<b className={first>2000?'late':''}> · {first} ms to audio</b>}
      {stop!==null&&' · '+stop+' ms cancel call'}</output>
    <details>
      <summary>{info?.reference?'Reference saved · replace WAV':'Add a voice reference'}</summary>
      <p>Only use a voice you have permission to clone. Choose 3–30 seconds of clean mono PCM WAV, 16-bit, 16–24 kHz. Saving replaces assets/voice/reference.wav.</p>
      <input aria-label="Reference WAV" type="file" accept=".wav,audio/wav" onChange={e=>{setFile(e.target.files?.[0]);setStatus('')}}/>
      <Button type="button" variant="outline" disabled={!file||saving||active} onClick={async()=>{
        if(!file)return
        busy(true)
        try{await voice.upload(file);setStatus('Saved locally.');setFile(undefined)}
        catch(e){setStatus(e instanceof Error?e.message:'Upload failed.')}
        finally{busy(false)}
      }}>Save reference</Button>
      <p role="status">{status}</p>
      {info?.reference&&<label>Words in the sample · optional with Whisper
        <textarea rows={2} maxLength={600} value={script} onChange={e=>useVoice.setState({script:e.target.value})}/>
      </label>}
      <p>Only F5 clones the sample. {info?.providers.includes('f5tts')?'Choose F5 or Automatic, then Test voice.':'Install F5 to clone. Other voices use presets.'}</p>
    </details>
  </section>
}
