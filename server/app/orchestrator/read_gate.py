"""Non-mutating scope checks and additional process permits. Gate owns all approvals."""
from fastapi import HTTPException
from .gate import Gate, digest
from ..tools.commands import AUTH, parse
from ..tools.registry import REGISTRY
from ..memory.store import now


class Guard(Gate):
    def check_read(self,agent,tool,ctx):
        if self.epoch!=ctx["epoch"] or agent in self.hub.router.disabled:
            raise HTTPException(409,"Stopped or specialist disabled.")
        for scope in {"calendar_query":["calendar_read"],"gmail_list":["read"],"gmail_read":["read"],
                      "git_info":["files"],"sandbox_fs":["files"],"workspace_read":["files"]}.get(tool,[]):
            self.hub.check(scope)

    def execute(self,a,epoch):
        if a["action"]["kind"]!="sandbox_exec":
            return super().execute(a,epoch)
        if a["state"]!="executing" or not a["hash"]==digest(a["action"]):
            raise HTTPException(409,"Invalid command approval.")
        token=AUTH.set(lambda:self.epoch==epoch and "files" not in self.hub.revoked and "coding" not in self.hub.router.disabled)
        try:
            return super().execute(a,epoch)
        finally:
            AUTH.reset(token)

    def workspace_read(self,ctx,command):
        # A user-authored, exact C0 command is required. A model has no command authority.
        self.check_read("coding","workspace_read",ctx)
        if ctx.get("tainted") or command.profile!="C0" or parse(ctx["original"])!=command:
            raise HTTPException(403,"Ask for an allowed read in a separate turn.")
        rec=dict(hash=digest(command.model_dump()),id=None,agent="coding",rev=1,ts=now(),
                 action=dict(kind="workspace_read",provider="local"))
        def log(status):
            with self.store.session() as conn:
                self.audit(conn,rec,status)
        log("executing")
        token=AUTH.set(lambda:self.epoch==ctx["epoch"] and "files" not in self.hub.revoked and "coding" not in self.hub.router.disabled)
        try:
            data=REGISTRY["workspace_read"].call(ctx,**command.model_dump())
        except Exception:
            log("failed")
            raise
        finally:
            AUTH.reset(token)
        log("completed")
        self.hub.used("files")
        return data
