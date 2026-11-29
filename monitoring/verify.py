import json
import time
import urllib.error
import urllib.parse
import urllib.request


def get(url):
    with urllib.request.urlopen(url, timeout=5) as response:
        return response.read()


def wait(check):
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        try:
            if check():
                return
        except (OSError, KeyError, IndexError, ValueError):
            pass
        time.sleep(2)
    raise RuntimeError("monitoring verification timed out")


def query(expr):
    params = urllib.parse.urlencode({"query": expr})
    result = json.loads(get("http://prometheus:9090/api/v1/query?" + params))["data"]["result"]
    return float(result[0]["value"][1])


wait(lambda: json.loads(get("http://api:8080/version"))["version"] == "monitoring-lab")
wait(lambda: query('up{job="go-api"}') == 1)
for _ in range(3):
    get("http://api:8080/version")
for path in ("/synthetic-missing-one", "/synthetic-missing-two"):
    try:
        get("http://api:8080" + path)
    except urllib.error.HTTPError as exc:
        assert exc.code == 404
        exc.close()
    else:
        raise AssertionError("expected synthetic 404")
wait(lambda: query('go_api_http_requests_total{route="other",code="404"}') == 2)
wait(lambda: query('go_api_http_requests_total{route="/version",code="200"}') >= 3)
wait(lambda: query('ALERTS{alertname="SyntheticHTTPNotFound",alertstate="firing"}') == 1)
print("PASS: real Prometheus scraped Go counters and fired the local synthetic error rule; no external notification")
