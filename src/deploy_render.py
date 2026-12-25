import json
import os
import secrets
import string
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API_BASE = "https://api.render.com/v1"
REPO_URL = "https://github.com/malekhashem2009-stack/clientdock-saas"
SERVICE_NAME = "clientdock-saas"
POSTGRES_NAME = "clientdock-db"
REGION = "frankfurt"
BRANCH = "main"


def project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def read_env_file(path: Path) -> dict:
    data = {}
    if not path.exists():
        return data
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        data[k.strip()] = v.strip().strip('"').strip("'")
    return data


def upsert_env_file(path: Path, updates: dict):
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    seen = set()
    out = []
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            k = stripped.split("=", 1)[0].strip()
            if k in updates:
                out.append(f"{k}={updates[k]}")
                seen.add(k)
                continue
        out.append(line)
    for k, v in updates.items():
        if k not in seen:
            out.append(f"{k}={v}")
    path.write_text("\n".join(out).rstrip() + "\n", encoding="utf-8")
    os.chmod(path, 0o600)


def load_api_key() -> str:
    key = os.environ.get("RENDER_API_KEY", "").strip()
    if key:
        return key
    for path in (project_root() / ".env", Path.home() / ".render.env"):
        val = read_env_file(path).get("RENDER_API_KEY", "").strip()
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
        with urllib.request.urlopen(req, timeout=20) as resp:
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
    return data[0].get("owner", data[0])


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


def find_postgres(api_key: str, name: str):
    q = urllib.parse.urlencode({"name": name, "limit": 20})
    status, data = api_call("GET", f"/postgres?{q}", api_key)
    if status != 200 or not isinstance(data, list):
        return None
    for item in data:
        pg = item.get("postgres", item)
        if pg.get("name") == name:
            return pg
    return None


def ensure_postgres(api_key: str, owner_id: str):
    pg = find_postgres(api_key, POSTGRES_NAME)
    created = False
    if pg:
        print(f"ℹ️ قاعدة PostgreSQL موجودة مسبقاً: {POSTGRES_NAME} ({pg.get('id')}) | status={pg.get('status')}")
    else:
        payload = {
            "name": POSTGRES_NAME,
            "ownerId": owner_id,
            "plan": "free",
            "region": REGION,
            "version": "16",
            "databaseName": "clientdock",
            "databaseUser": "clientdock_user",
        }
        st, data = api_call("POST", "/postgres", api_key, payload)
        if st == 400:
            # Fallback to minimal schema if Render rejects optional fields
            minimal = {
                "name": POSTGRES_NAME,
                "ownerId": owner_id,
                "plan": "free",
                "region": REGION,
                "version": "16",
            }
            st, data = api_call("POST", "/postgres", api_key, minimal)
        if st not in (200, 201):
            print(f"⚠️ تعذّر إنشاء Render PostgreSQL تلقائياً (HTTP {st}): {json.dumps(data, ensure_ascii=False)}")
            return None
        pg = data.get("postgres", data)
        created = True
        print(f"✅ تم إنشاء قاعدة PostgreSQL على Render: {POSTGRES_NAME} ({pg.get('id')})")

    pg_id = pg.get("id")
    conn_url = ""
    for _ in range(4):
        cst, cdata = api_call("GET", f"/postgres/{pg_id}/connection-info", api_key)
        if cst == 200 and isinstance(cdata, dict):
            conn_url = cdata.get("internalConnectionString") or cdata.get("externalConnectionString") or ""
            if conn_url:
                break
        time.sleep(2)

    return {
        "id": pg_id,
        "name": POSTGRES_NAME,
        "created": created,
        "status": pg.get("status", "unknown"),
        "connection_url": conn_url,
    }


def sync_env_vars(api_key: str, service_id: str, updates: dict):
    st, existing = api_call("GET", f"/services/{service_id}/env-vars?limit=100", api_key)
    if st != 200 or not isinstance(existing, list):
        raise RuntimeError(f"فشل جلب متغيرات البيئة الحالية (HTTP {st}): {existing}")

    merged = {}
    for item in existing:
        ev = item.get("envVar", item)
        k = ev.get("key")
        v = ev.get("value")
        if k:
            merged[k] = v if v is not None else ""

    for k, v in updates.items():
        if v is not None:
            merged[k] = str(v)

    payload = [{"key": k, "value": v} for k, v in merged.items()]
    pst, pdata = api_call("PUT", f"/services/{service_id}/env-vars", api_key, payload)
    if pst not in (200, 201):
        raise RuntimeError(f"فشل تحديث متغيرات البيئة على Render (HTTP {pst}): {pdata}")
    print(f"✅ تم تحديث متغيرات البيئة على Render بنجاح ({len(merged)} متغير).")
    return sorted(merged.keys())


def ensure_local_admin_password() -> str:
    env_path = project_root() / ".env"
    env_data = read_env_file(env_path)
    pwd = env_data.get("ADMIN_PASSWORD", "").strip()
    if not pwd:
        alphabet = string.ascii_letters + string.digits
        pwd = "CD-" + "".join(secrets.choice(alphabet) for _ in range(14))
        upsert_env_file(env_path, {"ADMIN_PASSWORD": pwd})
        print("✅ تم توليد كلمة مرور إدارة قوية وحفظها في .env المحلي (معزولة عن Git).")
    else:
        print("ℹ️ تم استخدام كلمة مرور الإدارة المحفوظة مسبقاً في .env.")
    return pwd


def trigger_deploy(api_key: str, service_id: str):
    st, data = api_call("POST", f"/services/{service_id}/deploys", api_key, {"clearCache": "do_not_clear"})
    if st not in (200, 201):
        raise RuntimeError(f"فشل إطلاق النشر (HTTP {st}): {data}")
    dep = data.get("deploy", data)
    return dep.get("id"), dep.get("status", "created")


def provision_prod(api_key: str):
    owner = get_primary_owner(api_key)
    owner_id = owner["id"]
    svc = find_service(api_key, SERVICE_NAME)
    if not svc:
        raise RuntimeError(f"لم يتم العثور على الخدمة {SERVICE_NAME} على Render.")
    sid = svc["id"]
    url = (svc.get("serviceDetails") or {}).get("url", "")

    admin_pwd = ensure_local_admin_password()
    pg_info = ensure_postgres(api_key, owner_id)

    updates = {
        "APP_ENV": "production",
        "ADMIN_PASSWORD": admin_pwd,
    }
    if pg_info and pg_info.get("connection_url"):
        updates["DATABASE_URL"] = pg_info["connection_url"]
        print("✅ تم استخراج رابط PostgreSQL الداخلي وتجهيزه للربط مع الخدمة.")

    env_keys = sync_env_vars(api_key, sid, updates)
    deploy_id, dep_status = trigger_deploy(api_key, sid)
    print(f"✅ تم إطلاق النشر الجديد على Render: {deploy_id} (status={dep_status})")

    logs_dir = project_root() / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    state_file = logs_dir / "render_state.json"
    state = json.loads(state_file.read_text(encoding="utf-8")) if state_file.exists() else {}
    state.update({
        "service_id": sid,
        "service_url": url,
        "latest_deploy_id": deploy_id,
        "status": dep_status,
        "admin_protected": True,
        "postgres_id": pg_info.get("id") if pg_info else None,
        "postgres_name": POSTGRES_NAME if pg_info else None,
        "has_database_url": "DATABASE_URL" in updates,
        "env_keys": env_keys,
    })
    state_file.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    return state


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "provision-prod"
    api_key = load_api_key()
    if cmd == "provision-prod":
        res = provision_prod(api_key)
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print("Usage: deploy_render.py provision-prod")
        sys.exit(2)


if __name__ == "__main__":
    main()
