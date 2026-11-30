import base64
import json
import os
import time
from urllib import parse, request


def get(url,auth=None):
    req=request.Request(url,headers={"Authorization":auth} if auth else {})
    with request.urlopen(req,timeout=5) as response:
        return json.load(response)


def wait(check):
    for _ in range(90):
        try:
            if check(): return
        except (OSError,KeyError,ValueError,IndexError):
            pass
        time.sleep(2)
    raise RuntimeError("platform metrics timed out")


def query(base, expression, auth=None):
    data=get(base+"/api/v1/query?"+parse.urlencode({"query":expression}),auth)
    return float(data["data"]["result"][0]["value"][1])


wait(lambda: get("http://api:8080/version")["version"] == "metrics-lab")
prom="http://prometheus:9090"
checks={"count(up{job=~\"go-api|postgres|linux-fixture\"} == 1)":lambda x:x==3,
        "node_memory_MemTotal_bytes":lambda x:x>0,
        "count(node_cpu_seconds_total)":lambda x:x>0,
        "pg_up":lambda x:x==1,
        'sum(go_api_http_requests_total{route="/version",code="200"})':lambda x:x==1}
for expression, predicate in checks.items():
    wait(lambda: predicate(query(prom,expression)))
auth="Basic "+base64.b64encode(f"admin:{os.environ['LAB_GRAFANA_PASSWORD']}".encode()).decode()
grafana="http://grafana:3000"
wait(lambda: len(get(grafana+"/api/dashboards/uid/local-platform",auth)["dashboard"]["panels"])==3)
proxy=grafana+"/api/datasources/proxy/uid/local-platform"
for expression, predicate in checks.items():
    wait(lambda: predicate(query(proxy,expression,auth)))
print("PASS: three real Prometheus targets and Grafana proxy; Linux memory/CPU, PostgreSQL pg_up and exact Go request count verified")
