"""One local multipart transcription request. No proxies, redirects or credentials."""
import http.client
import io
import json
import os
import secrets
from urllib.parse import urlsplit
import wave

DEFAULT="http://127.0.0.1:8178/v1/audio/transcriptions"


def address():
    u=urlsplit(os.getenv("WHISPER_LOCAL_URL",DEFAULT))
    if (u.scheme!="http" or u.hostname not in ("127.0.0.1","::1") or u.username is not None or
            not u.path.startswith("/") or u.query or u.fragment or u.port==0):
        raise ValueError("Whisper requires an HTTP loopback IP")
    return u


def transcribe(pcm,language,partial=False):
    u=address()
    wav=io.BytesIO()
    with wave.open(wav,"wb") as f:
        f.setparams((1,2,16000,0,"NONE",""))
        f.writeframes(pcm)
    boundary=secrets.token_hex(18)
    def field(name,value):
        return f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
    data=field("model","whisper-1")+field("language",language)+field("response_format","json")
    data+=f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="audio.wav"\r\nContent-Type: audio/wav\r\n\r\n'.encode()
    data+=wav.getvalue()+f"\r\n--{boundary}--\r\n".encode()
    conn=http.client.HTTPConnection(u.hostname,u.port or 80,timeout=1.1 if partial else 12)
    try:
        conn.request("POST",u.path,data,{"Content-Type":"multipart/form-data; boundary="+boundary})
        r=conn.getresponse()
        if r.status!=200:
            raise ValueError("Transcription refused")
        result=json.loads(r.read(65537))
        if not isinstance(result.get("text"),str):
            raise ValueError("Unexpected transcript")
        return result["text"].strip()[:1000]
    finally:
        conn.close()
