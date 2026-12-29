// The launcher owns only the processes it starts. All paths are project-relative.
const fs = require('node:fs')
const path = require('node:path')
const net = require('node:net')
const {spawn,spawnSync} = require('node:child_process')
const {setTimeout:delay} = require('node:timers/promises')
const root = path.resolve(__dirname,'..')
const project = (...parts) => path.join(root,...parts)
const win = process.platform === 'win32'
const client = project('client')
const venv = project('server','.venv')
const python = path.join(venv,win ? 'Scripts/python.exe' : 'bin/python')
const vite = project('client','node_modules','vite','bin','vite.js')
const mode = process.argv[2] || 'all'
const children = new Set()
let stopping = false

function run(program,args,cwd=root){
  const out=spawnSync(program,args,{cwd,stdio:'inherit'})
  if(out.error)throw out.error
  if(out.status!==0)throw Error(path.basename(program)+' stopped. See the first error above.')
}
function checkFiles(){
  const needed=['.env.example','client/index.html','client/package.json','client/package-lock.json',
    'server/run.py','server/requirements.txt','server/app/main.py','server/app/models/offline.py',
    'client/src/components/Molten.tsx','client/src/pages/Offline.tsx','server/app/release.py',
    'client/src/pages/Onboarding.tsx','client/src/pages/Diagnostics.tsx','client/src/pages/Briefing.tsx']
  const missing=needed.filter(f=>!fs.existsSync(project(f)))
  if(missing.length)throw Error('Extract the entire ZIP into the same folder. Missing '+missing.join(', '))
}
function version([exe,...args]){
  const check='import sys; print(".".join(map(str,sys.version_info[:3])))'
  const out=spawnSync(exe,[...args,'-I','-c',check],{cwd:root,windowsHide:true,timeout:10000,encoding:'utf8'})
  return out.status===0 ? out.stdout.trim() : ''
}
function findPython(){
  const paths=win?[['python.exe']]:[['python'],['python3.13'],['python3']]
  if(win){
    const base=process.env.LOCALAPPDATA
    if(base){
      paths.push([path.join(base,'Programs','Python','Python313','python.exe')])
      paths.push([path.join(base,'Python','pythoncore-3.13-64','python.exe')])
    }
    if(process.env.ProgramFiles)paths.push([path.join(process.env.ProgramFiles,'Python313','python.exe')])
    paths.push(['py.exe','-3.13'])
  }
  return paths.find(p=>version(p).startsWith('3.13.'))
}
function prepareServer(){
  if(!fs.existsSync(project('.env'))){
    fs.copyFileSync(project('.env.example'),project('.env'),fs.constants.COPYFILE_EXCL)
  }
  if(!fs.existsSync(python)){
    const cmd=findPython()
    if(!cmd)throw Error('Python 3.13 not found. Check python --version in a new PowerShell window.')
    const [exe,...args]=cmd
    console.log('Creating the local Python environment using '+version(cmd))
    run(exe,[...args,'-m','venv',venv])
  }
  const current=version([python])
  if(!current.startsWith('3.13.'))throw Error('The existing server/.venv is not a working Python 3.13 environment. See README.md to keep a backup and replace it.')
  console.log('Rexy server Python '+current)
  const stamp=path.join(venv,'.rexy-requirements')
  const requirements=project('server','requirements.txt')
  const pins=current+'\n'+fs.readFileSync(requirements,'utf8')
  if(!fs.existsSync(stamp)||fs.readFileSync(stamp,'utf8')!==pins){
    console.log('Installing local server dependencies. Please leave this window open.')
    run(python,['-m','pip','install','-r',requirements])
    run(python,['-m','pip','check'])
    fs.writeFileSync(stamp,pins)
  }
}
function prepareClient(){
  const lock=JSON.parse(fs.readFileSync(project('client','package-lock.json'),'utf8'))
  const deps=lock.packages['']
  const expected={...deps.dependencies,...deps.devDependencies}
  const mismatch=Object.entries(expected).some(([name,want])=>{
    try{
      const pkg=path.join(client,'node_modules',name,'package.json')
      return JSON.parse(fs.readFileSync(pkg,'utf8')).version!==want
    }catch{return true}
  })
  const stamp=path.join(client,'node_modules','.rexy-install')
  const key=process.platform+' '+process.arch+' '+process.versions.node+'\n'+fs.readFileSync(project('client','package-lock.json'),'utf8')
  if(mismatch||!fs.existsSync(vite)||!fs.existsSync(stamp)||fs.readFileSync(stamp,'utf8')!==key){
    console.log('Installing client dependencies from the included lockfile.')
    if(win)run(process.env.ComSpec||'cmd.exe',['/d','/c','npm.cmd','ci','--no-fund'],client)
    else run('npm',['ci','--no-fund'],client)
    fs.writeFileSync(stamp,key)
  }
}
function checkPort(port){
  return new Promise((resolve,reject)=>{
    const probe=net.createServer()
    probe.once('error',()=>reject(Error('Local port '+port+' is busy. Close any older Rexy window and retry.')))
    probe.listen(port,'127.0.0.1',()=>probe.close(resolve))
  })
}
function stop(code=0){
  if(stopping)return
  stopping=true
  process.exitCode=code
  for(const child of children)child.kill()
}
function start(program,args,cwd){
  const child=spawn(program,args,{cwd,stdio:'inherit'})
  children.add(child)
  child.once('error',error=>{console.error(error.message);stop(1)})
  child.once('exit',(code,signal)=>{
    children.delete(child)
    if(!stopping)stop(signal==='SIGINT'?0:code??1)
  })
}
process.on('SIGINT',()=>stop())
process.on('SIGTERM',()=>stop())
async function main(){
  console.log('Rexy | 1.0 | Steps 0 through 11\nProject folder: '+root)
  checkFiles()
  if(!['all','server','browser'].includes(mode))throw Error('Use Start-Rexy.cmd.')
  const backend=mode!=='browser', frontend=mode!=='server'
  if(backend)await checkPort(8765)
  if(frontend)await checkPort(1420)
  if(backend)prepareServer()
  if(frontend)prepareClient()
  if(stopping)return
  if(backend){
    start(python,[project('server','run.py')],root)
    let ready=false
    const attempts=fs.existsSync(project('data','embeddinggemma-300m'))?360:60
    for(let i=0;i<attempts&&!stopping;i++){
      try{
        const res=await fetch('http://127.0.0.1:8765/health',{signal:AbortSignal.timeout(1000)})
        const health=await res.json()
        if(res.ok&&['ok','degraded'].includes(health.status)){
          ready=true
          console.log(health.status==='ok'?'Storage ready.':'Storage is starting or unavailable. Chat still works. Check the Memory tab for storage status.')
          break
        }
      }catch{/* Wait for Uvicorn to bind the loopback address. */}
      await delay(350)
    }
    if(stopping)return
    if(!ready)throw Error('Server did not respond on 127.0.0.1:8765. See the messages above.')
  }
  if(frontend){
    console.log('Open http://127.0.0.1:1420/ and keep this window open. Press Ctrl+C here to stop.')
    start(process.execPath,[vite,...(process.argv.includes('--no-open')?[]:['--open'])],client)
  }
}
main().catch(error=>{console.error(error.message);stop(1)})
