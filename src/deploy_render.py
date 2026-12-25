import json
import os
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API_BASE = "https://api.render.com/v1"
REPO_URL = "https://github.com/malekhashem2009-stack/clientdock-saas"
SERVICE_NAME = "clientdock-saas"
BRANCH = "main"


def load_api_key() -> str:
    key = os.environ.get("RENDER_API_KEY", "").strip()
    if key:
        return key
    candidates = [
        Path(__file__).resolve().parent.parent / ".env",
        Path.home() / ".render.env",
    ]
    for path in candidates:
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() == "RENDER_API_KEY":
                val = v.strip().strip('"').strip("'")
                if val:
                    return val
    raise RuntimeError("لم يتم العثور على RENDER_API_KEY في البيئة أو .env أو ~/.render.env")


def api_call(method: str, path: str, api_key: str, payload=None):
    url = f"{API_BASE}{path}"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
    }
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        try:
            err_json = json.loads(err_body)
        except Exception:
            err_json = {"raw": err_body}
        return e.code, err_json


def get_primary_owner(api_key: str):
    status, data = api_call("GET", "/owners?limit=20", api_key)
    if status != 200 or not isinstance(data, list) or not data:
        raise RuntimeError(f"فشل جلب حساب Render (HTTP {status}): {data}")
    owner = data[0].get("owner", data[0])
    return owner


def find_service(api_key: str, name: str):
    q = urllib.parse.urlencode({"name": name, "limit": 20})
    status, data = api_call("GET", f"/services?{q}", api_key)
    if status != 200 or not isinstance(data, list):
        raise RuntimeError(f"فشل البحث عن الخدمات (HTTP {status}): {data}")
    for item in data:
        svc = item.get("service", item)
        if svc.get("name") == name:
            return svc
    return None


def create_or_trigger_service(api_key: str):
    owner = get_primary_owner(api_key)
    owner_id = owner["id"]
    print(f"✅ تم المصادقة على Render بنجاح — المساحة: {owner.get('name')} ({owner_id})")

    existing = find_service(api_key, SERVICE_NAME)
    if existing:
        sid = existing["id"]
        details = existing.get("serviceDetails", {}) or {}
        url = details.get("url", "")
        print(f"ℹ️ الخدمة موجودة مسبقاً: {SERVICE_NAME} ({sid}) | URL: {url}")
        d_status, d_data = api_call("POST", f"/services/{sid}/deploys", api_key, {"clearCache": "do_not_clear"})
        if d_status not in (200, 201):
            raise RuntimeError(f"فشل تشغيل النشر الجديد (HTTP {d_status}): {d_data}")
        deploy_id = d_data.get("id") or d_data.get("deploy", {}).get("id")
        return {"service_id": sid, "service_url": url, "deploy_id": deploy_id, "created": False}

    payload = {
        "type": "web_service",
        "name": SERVICE_NAME,
        "ownerId": owner_id,
        "repo": REPO_URL,
        "autoDeploy": "yes",
        "branch": BRANCH,
        "envVars": [
            {"key": "APP_ENV", "value": "production"},
            {"key": "SECRET_KEY", "value": secrets.token_hex(32)},
            {"key": "AGENCY_NAME", "value": "ClientDock Studio"},
            {"key": "STRIPE_PAYMENT_LINK_STARTER", "value": "#waitlist"},
            {"key": "STRIPE_PAYMENT_LINK_AGENCY", "value": "#waitlist"},
        ],
        "serviceDetails": {
            "runtime": "python",
            "plan": "free",
            "region": "frankfurt",
            "healthCheckPath": "/api/health",
            "envSpecificDetails": {
                "buildCommand": "pip install -r requirements.txt",
                "startCommand": "gunicorn --chdir src app:app --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 60 --preload",
            },
        },
    }

    status, data = api_call("POST", "/services", api_key, payload)
    if status not in (200, 201):
        # Fallback if Render expects 'env' instead of 'runtime'
        if status == 400 and "runtime" in json.dumps(data).lower():
            payload["serviceDetails"].pop("runtime", None)
            payload["serviceDetails"]["env"] = "python"
            status, data = api_call("POST", "/services", api_key, payload)

    if status not in (200, 201):
        raise RuntimeError(f"فشل إنشاء الخدمة على Render (HTTP {status}): {json.dumps(data, ensure_ascii=False)}")

    svc = data.get("service", data)
    sid = svc.get("id")
    details = svc.get("serviceDetails", {}) or {}
    url = details.get("url", "")
    deploy_id = data.get("deployId")

    if not deploy_id and sid:
        ls_status, ls_data = api_call("GET", f"/services/{sid}/deploys?limit=1", api_key)
        if ls_status == 200 and isinstance(ls_data, list) and ls_data:
            deploy_id = ls_data[0].get("deploy", ls_data[0]).get("id")

    print(f"✅ تم إنشاء الخدمة على Render بنجاح!")
    return {"service_id": sid, "service_url": url, "deploy_id": deploy_id, "created": True}


def check_status(api_key: str, wait_seconds: int = 0):
    state_file = Path(__file__).resolve().parent.parent / "logs" / "render_state.json"
    if not state_file.exists():
        svc = find_service(api_key, SERVICE_NAME)
        if not svc:
            raise RuntimeError("الخدمة غير موجودة بعد على Render.")
        sid = svc["id"]
        url = (svc.get("serviceDetails") or {}).get("url", "")
        deploy_id = None
    else:
        state = json.loads(state_file.read_text(encoding="utf-8"))
        sid = state["service_id"]
        url = state.get("service_url", "")
        deploy_id = state.get("deploy_id")

    deadline = time.time() + max(0, wait_seconds)
    last_status = "unknown"
    while True:
        if deploy_id:
            st, d = api_call("GET", f"/services/{sid}/deploys/{deploy_id}", api_key)
            dep = d.get("deploy", d) if isinstance(d, dict) else {}
        else:
            st, arr = api_call("GET", f"/services/{sid}/deploys?limit=1", api_key)
            dep = arr[0].get("deploy", arr[0]) if (st == 200 and isinstance(arr, list) and arr) else {}
            deploy_id = dep.get("id")

        last_status = dep.get("status", f"http_{st}")
        print(f"Deploy {deploy_id} status: {last_status} | URL: {url}", flush=True)
        if last_status in ("live", "build_failed", "update_failed", "canceled", "deactivated"):
            break
        if time.time() >= deadline:
            break
        time.sleep(6)

    return {"service_id": sid, "service_url": url, "deploy_id": deploy_id, "status": last_status}


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "deploy"
    api_key = load_api_key()
    logs_dir = Path(__file__).resolve().parent.parent / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    state_file = logs_dir / "render_state.json"

    if cmd == "deploy":
        res = create_or_trigger_service(api_key)
        state_file.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(res, indent=2, ensure_ascii=False))
    elif cmd == "status":
        wait_s = int(sys.argv[2]) if len(sys.argv) > 2 else 0
        res = check_status(api_key, wait_seconds=wait_s)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        if res["status"] in ("build_failed", "update_failed", "canceled"):
            sys.exit(1)
    else:
        print("Usage: deploy_render.py [deploy|status [wait_seconds]]")
        sys.exit(2)


if __name__ == "__main__":
    main()
