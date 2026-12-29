"""Opt-in ten fixed public tasks. Never load the owner's env, DB or inbox."""
import os
import pytest
from app.tools import public

pytestmark=pytest.mark.skipif(os.environ.get("REXY_R1_PUBLIC_TESTS")!="1",reason="Opt in with -PublicTools")


@pytest.mark.parametrize("kind,topic",[
    ("weather","Pune"),("weather","Mumbai"),("weather","Delhi"),("weather","Bengaluru"),
    ("search","PostgreSQL"),("search","Solar energy"),("search","Linux"),("search","Python"),("search","pgvector"),
    ("food","3017620422003")
])
def test_live_provider(core,ask,monkeypatch,kind,topic):
    core.router.forced=False
    core.router.policy="auto"
    monkeypatch.setenv("REXY_PUBLIC_TOOLS","true")
    monkeypatch.setenv("SEARXNG_URL","")
    public.product.cache_clear()
    public.forecast.cache_clear()
    source=[]
    call=public.api
    def observed(*args,**kwargs):
        data=call(*args,**kwargs)
        source.append(data)
        return data
    monkeypatch.setattr(public,"api",observed)
    query={"weather":"weather in ","search":"research ","food":"food barcode "}[kind]+topic
    result=ask(query,local=False)
    tool={"weather":"weather_get","search":"web_search","food":"food_lookup"}[kind]
    assert result["sources"].get(tool)=="live" and source, "Provider unavailable. No simulated success."
    assert result["grounded"] and result["tainted"] and not result["approval_ids"]
    if kind=="weather":
        assert f'{float(source[-1]["current"]["temperature_2m"]):g} °C' in result["text"]
    if kind=="search":
        names={entry["title"] for entry in source[-1]["query"]["search"]}
        assert result["citations"] and all(r["title"] in names and r["url"].startswith("https://en.wikipedia.org/wiki/")
                                           for r in result["citations"])
    if kind=="food":
        assert source[0]["product"]["product_name"] in result["text"]
