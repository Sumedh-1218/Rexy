from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5,minutes=30))
MAIL = [
    ("kavya","Urgent · prototype review","Please confirm the prototype test slot by 4 pm today.",True),
    ("arjun","Meeting notes","Can we include revised drawings in next week’s meeting?",False),
    ("ira","Action required · venue","Please check the room number before the team arrives today.",True),
    ("team","Weekly digest","Demo slides and notes are ready for review.",False),
    ("club","Weekend volunteering","The volunteer list opens on Friday.",False),
]


class Mocks:
    def __init__(self):
        self.mail=[dict(id=str(i+1),sender=name+"@example.test",subject=sub,body=text,urgent=urgent,unread=i<4)
                   for i,(name,sub,text,urgent) in enumerate(MAIL)]
        self.sent=[]
        self.events=self.upcoming()

    def upcoming(self):
        base=datetime.now(IST).replace(hour=10,minute=0,second=0,microsecond=0)
        return [dict(id="sample-"+str(i),title=title,start_iso=(base+timedelta(days=i)).isoformat(),
                     end_iso=(base+timedelta(days=i,minutes=30)).isoformat(),location="Studio",attendees=[])
                for i,title in enumerate(("Prototype review","Design sync"),1)]

    def send(self,uid,payload_hash):
        self.sent.append((uid,payload_hash))
        del self.sent[:-100]
        return "Mock email sent. Nothing left this PC."
