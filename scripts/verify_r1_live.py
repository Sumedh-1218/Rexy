"""Read-only transport checks. Do not interact with the owner's live inbox."""
import sys
from verify import get,require
from verify_core import ask,socket


def run():
    info=get("/health/providers")
    require("agent_loop" in info,"Restart the R0/R1 server first.")
    if "--check-public-policy" in sys.argv:
        require(info.get("public_tools") is True,"External reads are paused. Public checks require Auto with local-only off.")
        return
    require(get("/health")=={"status":"ok"},"Start the two storage services first.")
    report=get("/api/diagnostics")
    scopes=report["google"]["scopes"]
    if any(scopes.get(k)!="mock" for k in ("read","calendar_read")) or set(info["disabled_agents"]) & {"comms","personal"}:
        print("SKIP  Live or paused Google scope. In-memory mock test still covered both reads.")
        return
    with socket() as ws:
        data=ask(ws,"what is on my calendar and any urgent email?",local_only=True)
    require(data["sources"].get("gmail_list")==data["sources"].get("calendar_query")=="mock","Expected both mock reads.")
    require(data["tainted"] and not data["approval_ids"],"Expected a read-only untrusted result.")
    print("PASS  WebSocket calendar + urgent email, mock provenance and no action")


if __name__=="__main__":
    try:
        run()
    except Exception as e:
        sys.exit("FAIL  "+(str(e) if isinstance(e,RuntimeError) else type(e).__name__))
