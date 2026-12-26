import {Wallet,HeartPulse,CalendarClock,MessagesSquare,Telescope,CodeXml,ScanEye,Orbit} from 'lucide-react'

export const agents=[
  {name:'Finance', icon:Wallet, color:'#28c69c', description:'Cash flow, budgets and expenses', tab:0},
  {name:'Health', icon:HeartPulse, color:'#fb7185', description:'Activity, sleep and wellness', tab:1},
  {name:'Personal Assistant', icon:CalendarClock, color:'#639bff', description:'Schedules, meetings and reminders', tab:2},
  {name:'Comms', icon:MessagesSquare, color:'#b488ff', description:'Contacts, mail and drafts', tab:3},
  {name:'Research', icon:Telescope, color:'#f6a443', description:'Research notes and sources', tab:4},
  {name:'Coding', icon:CodeXml, color:'#24c2e9', description:'Code review and debugging', tab:2},
  {name:'Screen/Vision', icon:ScanEye, color:'#f175cc', description:'On-demand screen analysis', tab:5},
  {name:'Meta/Life', icon:Orbit, color:'#9584ff', description:'Goals, reflection and journal', tab:4}
]
export const vault=[
  {name:'Finance',columns:['Category','Account','Amount'],rows:[
    ['Salary','Bank','+₹85,000'],['Rent','Bank','−₹18,000'],['Food','Card','−₹1,450'],['Transport','UPI','−₹320']]},
  {name:'Health',columns:['Date','Sleep','Steps'],rows:[['03 Jan','7.2 h','8,000'],['04 Jan','6.5 h','4,200']]},
  {name:'Tasks',columns:['Task','Priority','Status'],rows:[['Review budget','High','Open'],['Book dentist','Medium','Open']]},
  {name:'People',columns:['People / Meetings','Type','Details'],rows:[['Mom','Contact','Weekends'],['Team sync','Meeting','Zoom']]},
  {name:'Journal',columns:['Date','Summary','Mood'],rows:[['03 Jan','First day back','Good']]},
  {name:'Audit',columns:['Time','Action','Decision'],rows:[]}
]
export const schedule=[
  ['09:00','Daily briefing','15 min','#9b77ff'],
  ['10:00','Team sync','30 min','#22b8df'],
  ['14:30','Review budget','45 min','#f6a443'],
  ['17:00','Evening walk','30 min','#28c69c']
]
export const themes=['light','dark','auto'] as const
export type Theme=typeof themes[number]
export const read=(key:string)=>{try{return localStorage.getItem('rexy.'+key)}catch{return null}}
export const save=(key:string,value:string)=>{try{localStorage.setItem('rexy.'+key,value)}catch{/* Session-only in private windows. */}}

export const states = ['idle','listening','routing','thinking','speaking','permission_gate','offline'] as const
