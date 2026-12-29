// Static React rendering and state tests. No browser, microphone or network.
const fs=require('node:fs'), path=require('node:path'), os=require('node:os')
const {buildSync}=require('../client/node_modules/esbuild')
const assert=require('node:assert/strict')
const dir=fs.mkdtempSync(path.join(os.tmpdir(),'rexy-ui-'))
const file=path.join(dir,'fixture.cjs')
const saved=new Map()
Object.defineProperty(global,"localStorage",{value:{getItem:k=>saved.get(k)??null,setItem:(k,v)=>saved.set(k,v)}})
global.innerWidth=1080
global.innerHeight=760
global.window={setTimeout(){},dispatchEvent(){},addEventListener(){}}
global.document={addEventListener(){}}
global.fetch=()=>{throw Error('Unexpected network operation')}
try{
  buildSync({
    stdin:{contents:[
      "export * from './stores/desk'",
      "export * from './stores/bot'",
      "export * from './stores/shell'",
      "export {Robot} from './components/Robot'",
      "export {Reply} from './components/Reply'",
      "export {createElement as h} from 'react'",
      "export {renderToStaticMarkup as html} from 'react-dom/server'"
    ].join('\n'),resolveDir:path.resolve(__dirname,'../client/src')},
    platform:'node',bundle:true,format:'cjs',jsx:'automatic',outfile:file,
    define:{'process.env.NODE_ENV':'"production"'}
  })
  const ui=require(file), desk=ui.useDesk.getState
  const icons=ui.slugs.map((_,id)=>ui.html(ui.h(ui.Robot,{id})))
  assert.equal(new Set(icons).size,8)
  const id=ui.startTask('calendar and mail')
  ui.slugs.forEach((name,i)=>{ui.applyRoute(id,name);assert.equal(desk().active,i)})
  ui.selectAgent(0)
  ui.applyRoute(id,'health')
  assert.equal(desk().active,0)
  ui.selectAgent(null)
  ui.applyRoute(id,'health')
  assert.equal(desk().active,1)
  for(const edge of ['top','right','bottom','left']){
    ui.place({home:{x:.4,y:.5},edge})
    assert.equal(JSON.parse(saved.get('rexy.bot')).edge,edge)
    ui.reveal()
    assert.equal(ui.useBot.getState().place.edge,null)
  }
  ui.startTask('I am confused')
  assert.equal(desk().hint,'general')
  ui.finish(id,'Done')
  ui.tray()
  assert.ok(desk().panes.some(p=>p.kind==='history'))
  assert.equal(desk().panes.find(p=>p.id===id).state,'done')
  for(const theme of ['light','dark','auto']){
    ui.useShell.getState().setTheme(theme)
    assert.equal(saved.get('rexy.theme'),theme)
  }
  const html=ui.html(ui.h(ui.Reply,{message:{role:'assistant',agent:'comms',text:'<script>blocked</script>',
    sources:{calendar_query:'mock',gmail_list:'mock'},tainted:true,loop:{steps:['gmail_list']},
    citations:[{title:'blocked',url:'javascript:bad'}]}}))
  for(const text of ['Untrusted data','calendar query · mock','gmail list · mock','Model reads · 1'])assert.ok(html.includes(text))
  assert.ok(!html.includes('<script>')&&!html.includes('href="javascript:'))
  console.log('PASS  React source labels, escaping, themes, eight robots, lock, edge state, help and task tray')
}finally{
  fs.rmSync(dir,{recursive:true,force:true})
}
