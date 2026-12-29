"""Closed command vocabulary. Never interpolate user arguments into commands."""
import re

WAKE=re.compile(r"^\s*(?:(?:hey|hi|hello)[, ]+)?(?:rexy|rexie|rexi|raxy|reksy|rex[ -]?e|rik[sx]ai|रेक्सी|रेक्सि)(?=$|[\s,.!?।])[, .!?।]*",re.I)
COMMANDS={
    "stop":("stop","abort","cancel"),
    "finance":("open finance","show finance","show my finance"),
    "briefing":("briefing","daily briefing","open briefing","show daily briefing","show my daily briefing","give me my daily briefing","give me a daily briefing","morning briefing"),
    "vault":("open data vault","show data vault"),
    "calendar":("open daily ops","show schedule"),
    "dark":("dark mode",),"light":("light mode",),"auto":("auto theme",),
    "reset":("reset bot","reset mascot"),
    "new":("new chat","clear chat"),"mute":("mute",),"unmute":("unmute",),
    "repeat":("repeat that",)
}
LOOKUP={phrase:k for k,phrases in COMMANDS.items() for phrase in phrases}
CHANGES={"dark":"Dark theme","light":"Light theme","auto":"Automatic theme","reset":"Reset mascot position",
         "new":"Start a new conversation and keep history","mute":"Mute voice output","unmute":"Enable voice output"}


def parse(text):
    if isinstance(text,str):
        return LOOKUP.get(" ".join(WAKE.sub("",text).casefold().split()).rstrip(" .!?।"))


async def respond(core,command,emit,clock):
    agent={"finance":"finance","calendar":"personal","briefing":"personal"}.get(command,"meta")
    clock.update(route_agent=agent,route_confidence=1.,grounded=True)
    for k in ("decide","route","plan"):
        clock.mark(k)
    await emit(type="state",orb="routing")
    from .agents.registry import AGENTS
    await emit(type="routing",selected=[agent],agents=[dict(name=n,confidence=float(n==agent))
               for n in (agent,*(k for k in AGENTS if k!=agent))],manual=False)
    await emit(type="state",orb="thinking")
    await emit(type="step",step="dispatch",agent=agent)
    ids=[]
    if command in CHANGES:
        action=dict(kind="ui_change",preview={"command":command,"change":CHANGES[command]})
        await emit(type="state",orb="permission_gate")
        proposal=await core.gate.propose("meta",action,core.gate.epoch,True)
        ids.append(proposal["approval_id"])
        await emit(**proposal)
        text="Please confirm this change in the review window."
    else:
        await emit(type="instant",command=command)
        text={"briefing":"Your daily briefing is open.","finance":"Opened Finance.","vault":"Opened Data Vault.","calendar":"Opened Daily Ops.",
              "repeat":"Replay requested.","stop":"Stopped."}[command]
    clock.mark("tool")
    clock.mark("compose")
    clock.mark("first_token")
    await emit(type="token",text=text)
    await emit(type="message",agent=agent,final=True,text=text,cards=[],citations=[],approval_ids=ids,instant=command)
    return text
