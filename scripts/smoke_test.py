"""Is the running app all right? Asks the most important addresses once. Works for Docker and for a hosted address.

    python scripts/smoke_test.py                              http://localhost:8000
    python scripts/smoke_test.py https://my-app.example.com
"""
import json
import sys
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")


def ask(path, body=None):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(BASE + path, data, {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=60) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def main():
    bad = 0

    def check(name, test):
        nonlocal bad
        try:
            detail = test()
            print(f"ok    {name}: {detail}")
        except Exception as e:  # noqa: BLE001  (every problem is a failed check)
            bad += 1
            print(f"FAIL  {name}: {type(e).__name__} {e}")

    def health():
        status, text = ask("/health")
        assert status == 200, text
        h = json.loads(text)
        return f"model {h['model_version']}, {h['draws']} possible answers"

    def plan():
        t = json.loads(ask("/plan", {})[1])["totals"]
        assert t["gain_cr"]["mean"] > 0 and t["chance_plan_is_better"] > 0.5
        return f"₹{t['budget_cr']:.0f} crore, {t['gain_cr']['mean']:+.0f} crore of sales"

    def refuses():
        status, _ = ask("/plan", {"budget_cr": 9999})
        assert status == 422, f"status {status}"
        return "a budget that the model does not know is refused"

    def monitoring():
        m = json.loads(ask("/monitoring")[1])
        assert m["report"]["model_version"] == m["live"], "the monitoring report is about another model"
        return m["report"]["status"]

    def page(path):
        status, text = ask(path)
        assert status == 200 and "<html" in text and "not built" not in text, f"status {status}"
        return "page opens"

    for name, test in (("health", health), ("plan", plan), ("limits", refuses), ("monitoring", monitoring), ("home", lambda: page("/")), ("planner page", lambda: page("/planner/")), ("model health page", lambda: page("/monitor/"))):
        check(name, test)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
