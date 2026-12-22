"""Optional client for a configured planning gateway. The offline service never opens a network connection."""
import json
import http.client
import os
from urllib.parse import urlsplit
from .benchmark import BoundedProvider


class GatewayTransport:
    """Protocol: POST a bounded prompt + max_cost_cents; receive a JSON plan and reported cost.

    Deployment operators must configure a gateway which rejects charges above the per-call
    cap. Credentials stay in environment and Authorization headers only.
    """
    def __init__(self,url,allowed_host):
        parsed=urlsplit(url)
        if parsed.scheme!="https" or parsed.hostname!=allowed_host or not parsed.hostname or parsed.username or parsed.password or parsed.fragment or parsed.query:
            raise ValueError("Configure a trusted HTTPS planning endpoint and matching allowed hostname")
        self.host,self.port,self.path=parsed.hostname,parsed.port or 443,parsed.path or "/"
    def __call__(self,prompt,credential,reserved_cents):
        conn=http.client.HTTPSConnection(self.host,self.port,timeout=8)
        try:
            conn.request("POST",self.path,body=json.dumps({"prompt":prompt,"max_cost_cents":reserved_cents,"response_type":"plan"}).encode(),
                         headers={"Content-Type":"application/json","Authorization":"Bearer "+credential})
            resp=conn.getresponse()
            if resp.status!=200:
                raise ValueError(f"Planning gateway returned HTTP {resp.status}")
            raw=resp.read(16385)
            if len(raw)>16384: raise ValueError("Gateway response too large")
            body=json.loads(raw)
            if type(body.get("cost_cents")) is not int or not 0<=body["cost_cents"]<=reserved_cents:
                raise ValueError("Gateway did not confirm the configured cost bound")
            plan=body.get("plan")
            if not isinstance(plan,list) or not 1<=len(plan)<=5 or not all(isinstance(t,str) and 1<=len(t)<=400 for t in plan):
                raise ValueError("Gateway returned an invalid bounded plan")
            return {"mode":"live provider plan","plan":plan,"cost_cents":body["cost_cents"]}
        finally:
            conn.close()


def configured_provider():
    gateway=GatewayTransport(os.environ.get("ATLAS_PROVIDER_URL",""),os.environ.get("ATLAS_PROVIDER_HOST",""))
    return BoundedProvider(gateway,os.environ.get("ATLAS_PROVIDER_TOKEN"),int(os.environ.get("ATLAS_PROVIDER_MAX_CALLS","1")),
                           int(os.environ.get("ATLAS_PROVIDER_MAX_CENTS","0")))
