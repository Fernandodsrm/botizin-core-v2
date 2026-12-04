#!/usr/bin/env python3
"""BOTIZIN A22: diagnose tunnel polling without changing services.

Queries only loopback /readyz and /health?details=true. Prints safe,
bounded statuses and numerical counters, not secrets, URLs, commands, tokens,
IP addresses or arbitrary log lines. Compatible with tunnel-client v0.0.20.
"""
import json
import time
import urllib.error
import urllib.request

PORTS=(18080,18081)
COMPONENTS=("control-plane","mcp","oauth","dispatcher","response-delivery","queue","harpoon")
SAFE_FIELDS={"poll","attempt","success","fail","error","total","active",
             "inflight","received","completed","queued","backoff","retry",
             "consecutive","empty","nonempty","count","pending","accepted",
             "initialized","duration","age","timeout","requests","calls",
             "sent","status","state","ready"}
HEADERS={"User-Agent":"BOTIZIN-diagnostico-locais/1"}

def get_local(port,path):
    req=urllib.request.Request(f"http://127.0.0.1:{port}{path}",headers=HEADERS)
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req,timeout=4) as rsp:
            return rsp.status,rsp.read(60000)
    except urllib.error.HTTPError as exc:
        return exc.code,exc.read(1000)
    except (OSError,ValueError,urllib.error.URLError):
        return 0,b""

def safe_counters(details):
    """Only numeric/bool metrics with approved names. No string data leaks."""
    results=[]
    def collect(obj,path="",depth=0):
        if depth>5 or len(results)>=20:
            return
        if isinstance(obj,dict):
            for k,v in obj.items():
                if len(results)>=20:break
                name=str(k).lower()
                if isinstance(v,dict):
                    collect(v,path+name+".",depth+1)
                elif isinstance(v,(int,float,bool)) and not isinstance(v,str):
                    if any(token in name for token in SAFE_FIELDS):
                        results.append((path+name,v))
    collect(details)
    return results

def print_snapshot(tag):
    print("=== BOTIZIN TUNEL: "+tag+" ===",flush=True)
    for port in PORTS:
        ready,_=get_local(port,"/readyz")
        health_code,data=get_local(port,"/health?details=true")
        print("PORTA "+str(port)+" READY="+str(ready)+" HEALTH="+str(health_code),flush=True)
        if health_code!=200:
            continue
        try:
            health=json.loads(data)
        except (ValueError,UnicodeDecodeError):
            print("  health_json_indisponivel")
            continue
        print("  LIVE="+str(health.get("live"))+" READY_JSON="+str(health.get("ready")),flush=True)
        runtime=health.get("runtime") or {}
        print("  CLIENT_VERSION="+str(runtime.get("version","?"))+
              " LIFECYCLE="+str(runtime.get("lifecycle","?")),flush=True)
        components=health.get("components",{})
        if not isinstance(components,dict):
            continue
        for component in COMPONENTS:
            record=components.get(component)
            if not isinstance(record,dict):
                continue
            status=record.get("status","?")
            state=record.get("state","?")
            reason=record.get("reason_code","?")
            # Do not forward arbitrary text/HTTP URLs from a misconfigured server.
            def clean(v):
                v=str(v)
                return v[:60] if v.replace("_","").replace("-","").isalnum() else "omitido"
            print("  "+component+": status="+clean(status)+" state="+clean(state)+
                  " reason="+clean(reason),flush=True)
            for key,value in safe_counters(record.get("details",{})):
                print("    "+key[:90]+"="+str(value),flush=True)

if __name__=="__main__":
    print_snapshot("AMOSTRA 1")
    time.sleep(4)
    print_snapshot("AMOSTRA 2")
    print("FIM: nenhuma acao enviada a processos, interfaces ou firmwares.",flush=True)
