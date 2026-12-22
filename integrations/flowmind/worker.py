"""SmartSchool PostgreSQL admission outbox worker (dedicated deployment service)."""
import hashlib,hmac,json,os,time
from urllib.parse import urlsplit
from urllib.request import Request,build_opener,HTTPRedirectHandler,ProxyHandler
import psycopg
from psycopg.rows import dict_row

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def destinations():
    routes=json.loads(os.environ["SMARTSCHOOL_FLOWMIND_ROUTES"])
    for item in routes.values():
        p=urlsplit(item["url"])
        if p.scheme!="https" or not p.hostname or p.username or p.password or p.query or p.fragment or len(item["secret"])<32:raise ValueError("Invalid FlowMind route")
    return routes

def process(connection_string,routes):
    with psycopg.connect(connection_string,row_factory=dict_row) as db:
        item=db.execute("SELECT * FROM admission.flowmind_outbox WHERE sent=false AND attempts<8 AND next_at<=now() ORDER BY next_at LIMIT 1 FOR UPDATE SKIP LOCKED").fetchone()
        if not item:return False
        attempt=item["attempts"]+1
        db.execute("UPDATE admission.flowmind_outbox SET attempts=%s,next_at=now()+interval '2 minutes' WHERE id=%s",(attempt,item["id"]))
    sent=False
    try:
        route=routes[str(item["tenant_id"])]
        body=json.dumps({"id":item["id"],"type":"smartschool.student.admitted","source":"fervidex-smartschool","version":1,"data":{"student_id":str(item["student_id"])}},separators=(",",":")).encode()
        timestamp=str(int(time.time()))
        signature=hmac.new(route["secret"].encode(),timestamp.encode()+b"."+item["id"].encode()+b"."+body,hashlib.sha256).hexdigest()
        request=Request(route["url"],data=body,method="POST",headers={"Content-Type":"application/json","X-FlowMind-Timestamp":timestamp,"X-FlowMind-Delivery":item["id"],"X-FlowMind-Signature":signature})
        with build_opener(NoRedirect,ProxyHandler({})).open(request,timeout=15) as res:
            sent=200<=res.status<300
    except Exception:pass
    with psycopg.connect(connection_string) as db:
        db.execute("UPDATE admission.flowmind_outbox SET sent=%s,next_at=now()+(%s * interval '1 second') WHERE id=%s AND attempts=%s",(sent,min(3600,30*2**attempt),item["id"],attempt))
    return True

if __name__=="__main__":
    routes=destinations()
    dsn=os.environ["SMARTSCHOOL_FLOWMIND_DATABASE_URL"]
    while True:
        try:
            if not process(dsn,routes):time.sleep(2)
        except Exception:time.sleep(5)
