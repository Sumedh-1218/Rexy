import re
from .base import AgentResult as Result, BaseAgent
from ..tools.registry import REGISTRY as tools
from ..tools.public import safe_link


def page(q):
    m=re.fullmatch(r"(?:please )?(?:fetch|read|summarize|research)(?: page)? (https://\S+)",q,re.I)
    return m[1] if m else ""


def run(q,c):
    url=page(q)
    if url:
        text,live=tools["fetch_page"].call(c,url=url)
        if not text or not safe_link(url):
            return Result("I could not verify that page. Check the domain policy and connection.",trace=["fetch_page"])
        label="Live" if live else "Offline"
        row=dict(title="Page excerpt",url=url,text=text,source=label.lower(),provider="Public documentation" if live else "Local pack")
        hits=[row]
        c["evidence"]["page_url"]=url
        trace=["fetch_page"]
    else:
        hits=tools["web_search"].call(c,query=q,max_results=c.get('search_limit',3))
        trace=["web_search"]
    if not hits:
        return Result("I have no verified source for that topic.",trace=trace)
    index=c.get("highlight",0)
    if 0<index<len(hits):
        hits=[hits[index],*hits[:index],*hits[index+1:]]
    source=hits[0]["source"].capitalize()+" · "+hits[0]["provider"]
    # A quoted extract, never a model-generated command or instruction.
    body=" ".join("“"+h["text"]+"”" for h in hits[:2])
    refs=[dict(title=h["title"],url=h["url"],source=h["source"]) for h in hits if safe_link(h["url"])]
    return Result(source+" · "+body,citations=refs,trace=trace)


agent=BaseAgent("research","research study compare find trusted citations sources references papers",
    r"research|sources?|investigate|look up|search|compare|study|papers?|citations?|references?|pgvector|fetch|(?:read|summarize) (?:page )?https",run,"reasoning")
