"""Scoped read registry. Action tools produce previews only."""
import json
from fastapi import HTTPException
from .public import enabled
from .commands import AUTH, LEGACY, Command, sandbox_exec
EXTERNAL={"weather_get","web_search","food_lookup","fetch_page"}
TAINTED=EXTERNAL|{"gmail_list","gmail_read","calendar_query","thread_summarize","sandbox_fs","git_info",
                  "workspace_read","csv_parse","pdf_read","ocr_extract","vision_describe","device_read","device_event"}

import ast
import operator
from dataclasses import dataclass
from decimal import Decimal, DecimalException
from ..agents.prompts import DOMAIN
from .local import READ
from ..integrations import gmail,calendar

OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv}


def calculator(expression):
    def evaluate(node):
        if isinstance(node,ast.Constant) and type(node.value) in (float,int):
            value=Decimal(str(node.value))
        elif isinstance(node,ast.BinOp) and type(node.op) in OPS:
            value=OPS[type(node.op)](evaluate(node.left),evaluate(node.right))
        elif isinstance(node,ast.UnaryOp) and isinstance(node.op,(ast.USub,ast.UAdd)):
            value=evaluate(node.operand)*(-1 if isinstance(node.op,ast.USub) else 1)
        else:
            raise ValueError
        if not value.is_finite() or abs(value)>10**18:
            raise ValueError
        return value
    try:
        if len(expression)<=96:
            return {"result":str(evaluate(ast.parse(expression,mode="eval").body))}
    except (ValueError,SyntaxError,DecimalException):
        pass
    return {"error":"Use small numbers, parentheses and +, −, * or /."}


FIELDS={
    "calculator":"expression","csv_parse":"file_path table",
    "finance_query":"start? end? category? min_amount?",
    "reminder_create":"title when_iso note?", "calendar_create":"title start_iso end_iso attendees?", "sandbox_fs":"path?", "weather_get":"location?",
    "propose_send_email":"to subject body","screen_capture":"window_title?",
    "web_search":"query max_results?","sandbox_exec":"cmd cwd? timeout_s?",
    "profile_write":"key value sensitive?", "todo_create":"title", "gmail_read":"id",
    "draft_reply":"body","thread_summarize":"text","journal_write":"text","daily_log_write":"text",
    "maps_lookup":"query","fetch_page":"url","pdf_read":"file_path","food_lookup":"query",
}
for op in ("create","update","delete"):
    FIELDS["propose_calendar_"+op]=("id " if op!="create" else "")+"title start_iso end_iso attendees? location?"
MUTATING={"propose_calendar_create","propose_calendar_update","propose_calendar_delete","profile_write","calendar_create","reminder_create","todo_create","journal_write",
          "daily_log_write","propose_send_email","screen_capture","sandbox_exec"}


def schema(name):
    if name=="workspace_read":
        return Command.model_json_schema()
    if name=="sandbox_exec":
        return {"type":"object","additionalProperties":False,"required":["cmd"],
                "properties":{"cmd":{"type":"string","enum":list(LEGACY)},"cwd":{"const":"."},
                              "timeout_s":{"type":"integer","minimum":1,"maximum":10}}}
    fields=FIELDS.get(name,"").split()
    special={"min_amount":{"type":"number"},"sensitive":{"type":"boolean","default":False},"value":{},
             "timeout_s":{"type":"integer","default":10},"max_results":{"type":"integer","default":5},
             "when_iso":{"type":"string","format":"date-time"}}
    for k in ("start","end"):
        special[k]={"type":"string","format":"date"}
    for k in ("attendees","to"):
        special[k]={"type":"array","items":{"type":"string"}}
    return {"type":"object","additionalProperties":False,"properties":{k:special.get(k,{"type":"string"}) for k in
            [f.rstrip("?") for f in fields]},"required":[f for f in fields if not f.endswith("?")]}


@dataclass(frozen=True)
class Tool:
    name: str

    @property
    def schema(self):
        return dict(name=self.name,description=self.name.replace("_"," "),parameters=schema(self.name))

    def call(self,context,**args):
        c=context
        if self.name not in REGISTRY:
            raise HTTPException(403,"Unknown tool refused.")
        if self.name in EXTERNAL:
            term=str(args.get("query") or args.get("location") or args.get("url") or "")
            names={v.casefold() for v in (c.get("owner",""),c.get("profile",{}).get("name","")) if isinstance(v,str) and len(v)>2}
            denied=any(v in term.casefold() for v in names) or c.get("deny_network",False)
            args["live"]=enabled(c) and not denied and args.get("live",True)
        owner=c.get("acting")
        if owner:
            if self.name not in BUNDLES[owner]:
                raise HTTPException(403,"Tool outside this specialist’s scope.")
            c["gate"].check_read(owner,self.name,c)
        cached=c.setdefault("tool_cache",{})
        tag=(self.name,json.dumps(args,sort_keys=True,default=str))
        if self.name in TAINTED:
            c.setdefault("tainted",set()).add(self.name)
        if self.name in MUTATING:
            if c.get("from_model"):
                raise HTTPException(403,"The model cannot issue mutations.")
            value=self._call(c,**args)
        elif tag in cached and self.name!="workspace_read":
            value=cached[tag]
        else:
            if self.name=="workspace_read" and (not AUTH.get() or c.get("from_model")):
                raise HTTPException(403,"A workspace permit is required.")
            c.setdefault("read_log",[]).append(self.name)
            if self.name in EXTERNAL and c.get("tainted",set())-EXTERNAL and c.get("from_model"):
                raise HTTPException(403,"Public lookup blocked after private input. Ask in a separate turn.")
            value=self._call(c,**args)
            cached[tag]=value
        label=provenance(self.name,value)
        if label:
            c.setdefault("sources",{})[self.name]=label
        if "evidence" in context:
            context["evidence"][self.name]=value
            from ..metrics import mark
            mark("tool")
        return value

    def _call(self,context,**args):
        if self.name in ("gmail_list","gmail_read"):
            messages,source=gmail.gmail_list(context["hub"],context.get("local_only",False))
            if self.name=="gmail_read":
                return next((m for m in messages if m["id"]==args["id"]),None)
            return messages,source
        if self.name=="calendar_query":
            return calendar.query(context["hub"],context.get("local_only",False))
        if self.name=="workspace_read":
            command=Command.model_validate(args)
            if command.profile!="C0":
                raise HTTPException(403,"Workspace reads are C0 only.")
            return sandbox_exec(**command.model_dump())
        if self.name in READ:
            return READ[self.name](**args)
        if self.name in MUTATING:
            return {"kind":self.name.removeprefix("propose_"),"preview":args,"requires_approval":True}
        if self.name=="calculator":
            return calculator(args["expression"])
        if self.name=="profile_read":
            return context["profile"]
        if self.name in ("finance_query","health_query"):
            group={"finance_query":"finance","health_query":"health"}[self.name]
            data,source=context["store"].samples(group)
            if group=="finance":
                data=[r for r in data if args.get("start","")<=str(r["date"])<=args.get("end","9999")
                      and (not args.get("category") or r["category"]==args["category"])
                      and ("min_amount" not in args or float(r["amount"])>=args["min_amount"])]
            return data,source
        return {"mock":True,"available":False,"tool":self.name}


def tools_for(name):
    return [Tool(t) for t in DOMAIN[name].split("Tools: ")[1].rstrip(".").split(", ")]


def provenance(name,value):
    if name in {"calendar_query","gmail_list"}:
        return "live" if value[1]=="connected" else "mock"
    if name in {"weather_get","food_lookup"}:
        return value.split(" · ",1)[0].lower()
    if name=="web_search":
        return value[0].get("source","offline") if value else "offline"
    if name=="fetch_page":
        return "live" if value[1] else "offline"
    if name in {"finance_query","health_query"}:
        return "mock" if str(value[1]).lower().startswith("sample") else "offline"
    if name in {"git_info","sandbox_fs","calculator","workspace_read","profile_read"}:
        return "offline"


BUNDLES={name:{t.name for t in tools_for(name)} for name in DOMAIN}
REGISTRY={t:Tool(t) for group in BUNDLES.values() for t in group}
