"""The judge's control page. It changes ordinary settings on the demo platform.

Corroborix has no address or token for this service. Keep it on a private network.
"""

from __future__ import annotations

import argparse
import json
import os
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

import uvicorn
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .stages import SETTINGS

_opener = build_opener(ProxyHandler({}))
IDEAS = [
    ("Cut the connection pool", "charge-pricing", "db.max_connections", "3"),
    ("Slow it down, nothing fails", "charge-pricing", "db.max_connections", "10"),
    ("Stop indexing: slower every run", "charge-pricing", "rates-db.index_new_rows", "false"),
    ("Ship a new pricing release", "charge-pricing", "release.version", "2.0.0"),
    ("Shrink worker memory", "charge-pricing", "worker.memory_limit_kb", "2"),
    ("Change the SQL", "shipment-transform", "sql.query", "SELECT shipment_id, zone, weight AS billable_kg FROM shipments"),
    ("Partner renames a column", "carrier-feed", "feed.weight_field", "weight_grams"),
    ("Partner sends gaps", "carrier-feed", "feed.missing_weight_share", "0.6"),
    ("Partner goes offline", "carrier-feed", "feed.enabled", "false"),
    ("Raise parallel requests", "shipment-ingest", "client.parallel_requests", "12"),
    ("Reduce warehouse access", "revenue-warehouse", "iam.role", "reader"),
    ("Harmless change", "charge-pricing", "log.retention_days", "30"),
]


class Request_(BaseModel):
    stage: str = Field(max_length=60)
    parameter: str = Field(max_length=80)
    value: str = Field(max_length=500)
    summary: str = Field(default="", max_length=200)


def create_app(stages: dict[str, str], token: str) -> FastAPI:
    app = FastAPI(title="Platform control", docs_url=None, redoc_url=None, openapi_url=None)

    def call(url: str, body: dict[str, Any] | None = None) -> Any:
        request = Request(url, data=json.dumps(body).encode() if body else None, method="POST" if body else "GET",
                          headers={"Content-Type": "application/json", "X-Control-Token": token})
        with _opener.open(request, timeout=4) as response:
            return json.loads(response.read())

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"service": "platform-control", "status": "up"}

    @app.get("/state")
    def state() -> list[dict[str, Any]]:
        found = []
        for name, url in stages.items():
            try:
                health_, config = call(f"{url}/health"), call(f"{url}/evidence/config")
                found.append({"stage": name, "last_run": health_["last_run"], "error": health_["error"], "settings": config["settings"], "defaults": SETTINGS[name]})
            except (URLError, OSError, ValueError):
                found.append({"stage": name, "last_run": "DOWN", "error": "The process does not answer.", "settings": {}, "defaults": SETTINGS[name]})
        return found

    @app.post("/change")
    def change(body: Request_, x_requested_with: str = Header(default="")) -> Any:
        # A custom header forces a browser preflight, so other sites cannot send this.
        if x_requested_with != "platform-control":
            raise HTTPException(403, "Use the control page.")
        if body.stage not in stages:
            raise HTTPException(404, "There is no such stage.")
        try:
            return call(f"{stages[body.stage]}/settings", {"parameter": body.parameter, "value": body.value, "summary": body.summary})
        except HTTPError as exc:
            raise HTTPException(exc.code, json.loads(exc.read()).get("detail", "refused")) from None
        except (URLError, OSError):
            raise HTTPException(502, "The stage does not answer.") from None

    @app.get("/", response_class=HTMLResponse)
    def page() -> str:
        return PAGE.replace("__IDEAS__", json.dumps(IDEAS))

    return app


PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Platform control</title>
<style>
:root{color-scheme:dark}body{margin:0;background:#0b0b0c;color:#f2f2f2;font:14px/1.5 system-ui,sans-serif}main{max-width:1080px;margin:auto;padding:28px 20px}
h1{font-size:20px;margin:0}h2{font-size:15px;margin:28px 0 8px}p{color:#a1a1aa;margin:4px 0 0;max-width:70ch}
button,input{font:inherit;color:inherit;background:#1f1f22;border:1px solid #3a3a40;border-radius:6px;padding:6px 10px}button{cursor:pointer}
button:hover{border-color:#d9a75b}:focus-visible{outline:2px solid #d9a75b;outline-offset:1px}#ideas{display:flex;flex-wrap:wrap;gap:8px}
section{border-top:1px solid #2a2a2e;padding:14px 0}section header{display:flex;gap:12px;align-items:baseline;flex-wrap:wrap}.ok{color:#5cc98b}.bad{color:#ef5350}
.err{color:#a1a1aa;font-size:13px;overflow-wrap:anywhere}form{display:grid;grid-template-columns:230px 1fr auto;gap:8px;margin-top:8px;align-items:center}
label{font-family:ui-monospace,monospace;font-size:12.5px}.changed{color:#d9a75b}#msg{min-height:1.5em;color:#d9a75b}@media(max-width:640px){form{grid-template-columns:1fr}}
</style><main><h1>Platform control</h1><p>Change any setting on the running platform. Nothing here tells Corroborix what you did.
Stages run every two seconds and pass real data to the next one.</p><p id="msg" role="status"></p>
<h2>Ideas</h2><div id="ideas"></div><h2>Stages, in order</h2><button id="reset">Restore every default</button><div id="stages"></div></main><script>
const ideas=__IDEAS__,$=s=>document.querySelector(s),box=$('#stages');let last=[];
async function change(stage,parameter,value){const r=await fetch('/change',{method:'POST',headers:{'Content-Type':'application/json','X-Requested-With':'platform-control'},body:JSON.stringify({stage,parameter,value:String(value)})});
const b=await r.json();$('#msg').textContent=r.ok?`${b.change_id}: ${stage} ${parameter} is now ${b.new_value}`:b.detail;await load()}
for(const [t,s,p,v] of ideas){const b=document.createElement('button');b.textContent=t;b.title=`${s}: ${p} = ${v}`;b.onclick=()=>change(s,p,v);$('#ideas').append(b)}
$('#reset').onclick=async()=>{let n=0;for(const s of last)for(const [k,v] of Object.entries(s.defaults))if(s.settings[k]!==undefined&&s.settings[k]!==v){await change(s.stage,k,v);n++}$('#msg').textContent=`${n} setting(s) restored.`};
async function load(){try{last=await(await fetch('/state')).json()}catch{$('#msg').textContent='The control service does not answer.';return}
for(const s of last){let el=document.getElementById(s.stage);if(!el){el=document.createElement('section');el.id=s.stage;el.innerHTML='<header><strong></strong><span class="st"></span></header><div class="err"></div>';el.querySelector('strong').textContent=s.stage;box.append(el)}
const st=el.querySelector('.st');st.textContent=s.last_run==='FAILED'?'failing':s.last_run==='DOWN'?'not running':s.last_run?'working':'serving requests';st.className='st '+(['FAILED','DOWN'].includes(s.last_run)?'bad':'ok');el.querySelector('.err').textContent=s.error||'';
for(const [k,v] of Object.entries(s.settings)){let f=el.querySelector(`form[data-k="${k}"]`);if(!f){f=document.createElement('form');f.dataset.k=k;const l=document.createElement('label'),i=document.createElement('input'),b=document.createElement('button');l.textContent=k;l.htmlFor=i.id=s.stage+k;b.textContent='Apply';f.append(l,i,b);f.onsubmit=e=>{e.preventDefault();i.blur();change(s.stage,k,i.value)};el.append(f)}
const i=f.querySelector('input');if(document.activeElement!==i&&i.dataset.v!==String(v)){i.value=v;i.dataset.v=String(v)}f.querySelector('label').className=v===s.defaults[k]?'':'changed'}}}
load();setInterval(load,2000)</script></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8200)
    parser.add_argument("--stage", action="append", required=True, metavar="NAME=URL")
    args = parser.parse_args()
    stages = dict(item.split("=", 1) for item in args.stage)
    uvicorn.run(create_app(stages, os.environ.get("PLATFORM_CONTROL_TOKEN", "local-demo")), host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
