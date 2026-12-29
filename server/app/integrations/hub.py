"""Capability checks for a single local owner."""
from fastapi import HTTPException
from ..memory.store import now
from .google import Google, SCOPES
from .mocks import Mocks

PERMISSIONS=(*SCOPES,"microphone","screen","files","notifications")


class Hub:
    def __init__(self,store,router):
        self.store,self.router=store,router
        self.mock=Mocks()
        self.google=Google(lambda:router.blocked)
        self.last={}
        self.revoked=set()
        self.timeout=60
        self.blur=False

    def load(self,options):
        self.timeout=options.get("approval_timeout",60)
        self.blur=options.get("blur_screen",False)
        self.revoked=set(options.get("revoked_permissions",[]))

    def check(self,name):
        if name in self.revoked:
            raise HTTPException(403,"Access paused. Check Settings → Permissions.")

    def live(self,scope,offline=False):
        self.check(scope)
        if self.google.mode(scope)=="mock":
            return False
        if offline or self.router.blocked:
            raise HTTPException(403,"Google is connected but paused in local-only or offline mode.")
        return True

    def used(self,name):
        self.last[name]=now()

    def status(self):
        return dict(configured=self.google.configured,locked=self.google.locked,
                    paused=self.router.blocked,timeout=self.timeout,blur=self.blur,
                    permissions={k:dict(mode=self.google.mode(k) if k in SCOPES else "device",
                    enabled=k not in self.revoked,last=self.last.get(k)) for k in PERMISSIONS})
