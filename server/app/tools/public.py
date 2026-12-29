"""Public reads. Only fixed API origins may use the system HTTPS proxy.
Configurable destinations use direct, pinned TLS. No redirects or cookies.
"""
from datetime import datetime
import functools
from html.parser import HTMLParser
import http.client
import ipaddress
import json
import math
import os
import re
import socket
import ssl
import time
from urllib.parse import quote, unquote, urlencode, urlsplit
import httpx

from ..agents.pack import lookup, pack
from ..memory.facts import SECRET, sensitive

AGENT="Rexy/1.1 (personal assistant, local desktop client)"
DEFAULT_HOSTS="docs.python.org,react.dev,fastapi.tiangolo.com,github.com,docs.ollama.com,en.wikipedia.org"
APIS={"api.open-meteo.com","geocoding-api.open-meteo.com","world.openfoodfacts.org","en.wikipedia.org"}
LIMIT=256*1024
HEADER={"Accept-Encoding":"identity","User-Agent":AGENT}
IGNORED={"style","script","svg","template","noscript","form","iframe","object","nav","header","footer","aside"}
HOST=re.compile(r"(?=.{3,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}")
INSTRUCTION=re.compile(r"ignore (?:all |the )?(?:prior|previous|above)|(?:system|assistant|developer)\s*:|(?:send_email|sandbox_exec|powershell|cmd\.exe|call the tool|run the command)",re.I)
FAILURES=(OSError,ValueError,TypeError,IndexError,KeyError,AttributeError,http.client.HTTPException,httpx.HTTPError,ImportError,OverflowError,RecursionError)


def enabled(c):
    return bool(c.get("hub") and not c.get("local_only") and not c["hub"].router.blocked
                and os.getenv("REXY_PUBLIC_TOOLS","true").lower()=="true")


def safe_link(url):
    if not isinstance(url,str) or len(url)>1600 or re.search(r"[\s\\\x00-\x1f\x7f]",url):
        return False
    try:
        a=urlsplit(url)
        host=a.hostname or ""
        return bool(a.scheme=="https" and a.netloc==host and HOST.fullmatch(host)
                    and not host.endswith((".local",".localhost",".internal",".lan",".test",".invalid",".home",".arpa"))
                    and not re.search(r"[\x00-\x1f\\]",unquote(url))
                    and not SECRET.search(unquote(url)) and not sensitive(unquote(url)))
    except ValueError:
        return False


def resolve(host):
    ips=[ipaddress.ip_address(row[4][0]) for row in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)]
    if not ips or any(not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_link_local
                      or ip.is_loopback or ip.is_unspecified or getattr(ip,"ipv4_mapped",None)
                      or (ip.version==6 and (ip.sixtofour or ip.teredo or ip in ipaddress.ip_network("64:ff9b::/96")))
                      for ip in ips):
        raise ValueError("Non-public address")
    return str(min(ips,key=lambda ip:ip.version))


class DirectTLS(http.client.HTTPSConnection):
    def connect(self):
        ip=resolve(self.host)
        sock=socket.create_connection((ip,443),timeout=self.timeout)
        try:
            self.sock=self._context.wrap_socket(sock,server_hostname=self.host)
        except BaseException:
            sock.close()
            raise


def chunked(chunks,deadline):
    out=bytearray()
    for chunk in chunks:
        if time.monotonic()>deadline or len(out)+len(chunk)>LIMIT:
            raise ValueError("Response budget exhausted")
        out.extend(chunk)
    return bytes(out)


def direct(url,allowed,types):
    if not safe_link(url):
        raise ValueError("Bad public URL")
    a=urlsplit(url)
    if a.hostname not in allowed or a.fragment:
        raise ValueError("Domain not permitted")
    deadline=time.monotonic()+6
    conn=DirectTLS(a.hostname,443,timeout=3,context=ssl.create_default_context())
    try:
        path=quote(a.path or "/",safe="/-._~%")
        conn.request("GET",path+("?"+a.query if a.query else ""),headers=HEADER)
        res=conn.getresponse()
        if (res.status!=200 or res.headers.get_content_type() not in types
                or res.getheader("Content-Encoding","identity")!="identity"
                or int(res.getheader("Content-Length","0"))>LIMIT):
            raise ValueError("Unusable response")
        return chunked(iter(lambda:res.read1(16384),b""),deadline)
    finally:
        conn.close()


def api(host,path,**fields):
    if host not in APIS or not path.startswith("/") or path.startswith("//"):
        raise ValueError("Unsupported endpoint")
    # No user-controlled host. Proxies are only honored for these public GETs.
    deadline=time.monotonic()+7
    proxy=os.getenv("HTTPS_PROXY") or os.getenv("https_proxy") or None
    context=ssl.create_default_context()
    for attempt in range(2):
        remaining=deadline-time.monotonic()
        if remaining<.2:
            raise TimeoutError
        try:
            with httpx.stream("GET","https://"+host+path,params=fields,headers=HEADER,follow_redirects=False,
                              verify=context,timeout=min(remaining,6),trust_env=False,proxy=proxy) as r:
                if attempt==0 and r.status_code in (502,503,504) and "retry-after" not in r.headers:
                    continue
                if r.status_code!=200 or r.headers.get("Content-Encoding","identity")!="identity":
                    raise ValueError("Service unavailable")
                return json.loads(chunked(r.iter_raw(),deadline))
        except (httpx.TimeoutException,httpx.ReadError):
            if attempt:
                raise


class Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.chunks=[]
        self.depth=0
    def handle_starttag(self,tag,attrs):
        if tag in IGNORED:
            self.depth+=1
    def handle_endtag(self,tag):
        if tag in IGNORED:
            self.depth=max(0,self.depth-1)
    def handle_data(self,value):
        if not self.depth:
            self.chunks.append(value)


def clean(raw,length=340):
    parser=Text()
    parser.feed(str(raw)[:LIMIT])
    parser.close()
    s=" ".join(" ".join(parser.chunks).split())
    s=re.sub(r"https?://\S+|[\x00-\x1f\u200b-\u200f\u202a-\u202e\u2066-\u2069]"," ",s)[:length]
    if INSTRUCTION.search(s) or SECRET.search(s) or sensitive(s):
        return ""
    return s.strip()


def fetch_page(url,live=False):
    cached=next((r["text"] for r in pack("research") if r["url"]==url),None)
    if live:
        hosts={h.strip().lower() for h in os.getenv("REXY_FETCH_HOSTS",DEFAULT_HOSTS).split(",")}
        try:
            raw=direct(url,hosts,{"text/html","text/plain"})
            text=clean(raw.decode("utf8","replace"),700)
            if text:
                return text,True
        except FAILURES:
            pass
    return cached,False


def public_terms(value):
    return (0<len(value)<=120 and not SECRET.search(value) and not sensitive(value)
            and not re.search(r"\b(my|mine|our|me|i|gmail|health|patient|diagnos\w*|inbox|calendar|private)\b",value,re.I)
            and bool(re.fullmatch(r"[\w .,'()+?-]+",value)))


def web_search(query,max_results=3,live=False):
    term=re.sub(r"^(?:please )?(?:research|search(?: for)?|find sources (?:for|on)|look up)\s+","",query,flags=re.I)
    term=re.sub(r"\s+(?:with (?:sources|citations)|online)$","",term.strip(" ?."),flags=re.I)
    n=min(max_results,5)
    if live and public_terms(term):
        try:
            origin=os.getenv("SEARXNG_URL","").strip().rstrip("/")
            if origin:
                if not safe_link(origin) or origin!="https://"+str(urlsplit(origin).hostname):
                    raise ValueError("Use a public HTTPS origin")
                raw=direct(origin+"/search?"+urlencode({"q":term,"format":"json"}),
                           {urlsplit(origin).hostname},{"application/json"})
                rows=json.loads(raw)["results"]
                provider="SearxNG"
            else:
                data=api("en.wikipedia.org","/w/api.php",action="query",list="search",srsearch=term,format="json")
                rows=[dict(title=x["title"],content=x["snippet"],url="https://en.wikipedia.org/wiki/"+
                           quote(x["title"].replace(" ","_"),safe="()_")) for x in data["query"]["search"][:10]]
                provider="Wikipedia"
            result=[]
            for item in rows[:15]:
                title,text=clean(item.get("title",""),110),clean(item.get("content",""))
                if title and text and safe_link(item.get("url")):
                    result.append(dict(title=title,text=text,url=item["url"],source="live",provider=provider))
                if len(result)>=n:
                    break
            if result:
                return result
        except FAILURES:
            pass
    return [dict(r,source="offline",provider="Local pack") for r in lookup("research",query,n,False)
            if safe_link(r.get("url"))]


PLACES={"pune":(18.5204,73.8567),"mumbai":(19.076,72.8777),"delhi":(28.6139,77.209),
        "bengaluru":(12.9716,77.5946),"chennai":(13.0827,80.2707),"london":(51.5074,-0.1278)}


@functools.lru_cache(maxsize=64)
def forecast(city,bucket):
    if city.lower() in PLACES:
        lat,lon=PLACES[city.lower()]
    else:
        place=api("geocoding-api.open-meteo.com","/v1/search",name=city,count=1)["results"][0]
        lat,lon=float(place["latitude"]),float(place["longitude"])
        if not -90<=lat<=90 or not -180<=lon<=180:
            raise ValueError
        city=clean(place["name"],50)
        if not city:
            raise ValueError
    data=api("api.open-meteo.com","/v1/forecast",latitude=lat,longitude=lon,current="temperature_2m")
    now=data["current"]
    if type(now["temperature_2m"]) not in (int,float):
        raise ValueError
    temp=float(now["temperature_2m"])
    datetime.strptime(now["time"],"%Y-%m-%dT%H:%M")
    if not -100<=temp<=70 or data["current_units"]["temperature_2m"]!="°C" or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d",now["time"]):
        raise ValueError
    return f"Live · Open-Meteo · {city.title()} {temp:g} °C at {now['time'].replace('T',' ')} UTC."


def weather_get(location="Pune",live=False):
    city=location.strip(" ?.!")
    if live and re.fullmatch(r"[A-Za-z .'-]{2,45}",city) and public_terms(city):
        try:
            return forecast(city,int(time.time()//600))
        except FAILURES:
            return "Offline · Open-Meteo is unavailable. I have no verified temperature. Please try again later."
    return "Offline · current weather is unavailable. No request was sent."


BARCODE=re.compile(r"(?:\d{8}|\d{12,14})")


@functools.lru_cache(maxsize=100)
def product(name,bucket):
    if BARCODE.fullmatch(name):
        item=api("world.openfoodfacts.org","/api/v2/product/"+name+".json",fields="product_name,nutriments")["product"]
    else:
        item=api("world.openfoodfacts.org","/cgi/search.pl",search_terms=name,search_simple=1,action="process",
                 json=1,page_size=1,fields="product_name,nutriments")["products"][0]
    title=clean(item["product_name"],75)
    if not title:
        raise ValueError
    values=[]
    for field,label,unit in (("energy-kcal","Energy","kcal"),("proteins","Protein","g"),("sugars","Sugar","g")):
        raw=item["nutriments"].get(field+"_100g")
        if type(raw) in (int,float):
            v=float(raw)
            if math.isfinite(v) and 0<=v<=(1000 if field=="energy-kcal" else 100):
                values.append(f"{label} {v:g} {unit}")
    if not values:
        raise ValueError
    return f"Live · Open Food Facts · {title} per 100 g. "+", ".join(values)+". Check the package label."


def gtin(code):
    if not BARCODE.fullmatch(code):
        return False
    return sum(int(d)*(3 if i%2 else 1) for i,d in enumerate(reversed(code)))%10==0


def food_lookup(query,live=False):
    # Only a public product name or explicit GTIN. Never transmit a health question or personal metrics.
    m=re.fullmatch(r"(?:please )?(?:food(?: lookup)?|(?:nutrition|protein|calories)(?: facts)? (?:in|of|for))\s+(?:barcode\s+)?([a-z][a-z '-]{1,45}|\d{8}|\d{12,14})[.?!]?",query.strip(),re.I)
    term=m[1].lower() if m else ""
    if live and term and (gtin(term) or term and term[0].isalpha() and public_terms(term) and not re.search(r"\b(and|with|allergy|insulin|weight|blood|diet|sleep|steps)\b",term)):
        try:
            return product(term,int(time.time()//3600))
        except FAILURES:
            return "Offline · verified nutrition data is unavailable. Check the package label."
    return "Offline · nutrition data is unavailable. No request was sent. Check the package label."
