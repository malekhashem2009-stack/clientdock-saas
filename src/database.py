import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "clientdock.db"


def _is_pg_url(value) -> bool:
    if not isinstance(value, str):
        return False
    low = value.strip().lower()
    return low.startswith("postgres://") or low.startswith("postgresql://")


def normalize_postgres_url(raw_url: str) -> str:
    url = raw_url.strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    query_params = dict(parse_qsl(parsed.query, keep_blank_values=True))
    if "sslmode" not in query_params and "." in host and host not in ("localhost", "127.0.0.1", "::1", ""):
        query_params["sslmode"] = "require"
    new_query = urlencode(query_params)
    return urlunparse(parsed._replace(query=new_query))


def resolve_database_target(db_path=None):
    """
    Returns (engine, target):
    - Explicit non-URL db_path forces SQLite (safe for isolated local tests).
    - Explicit postgres(ql):// db_path or DATABASE_URL env activates PostgreSQL/Supabase.
    - Otherwise falls back to SQLite (CLIENTDOCK_DB_PATH or DEFAULT_DB_PATH).
    """
    if db_path is not None:
        if _is_pg_url(db_path):
            return "postgresql", normalize_postgres_url(db_path)
        return "sqlite", Path(db_path)

    env_url = os.environ.get("DATABASE_URL", "").strip()
    if _is_pg_url(env_url):
        return "postgresql", normalize_postgres_url(env_url)

    env_path = os.environ.get("CLIENTDOCK_DB_PATH", "").strip()
    if env_path:
        return "sqlite", Path(env_path)
    return "sqlite", DEFAULT_DB_PATH


def get_db_path(db_path=None):
    engine, target = resolve_database_target(db_path)
    if engine == "postgresql":
        return target
    return Path(target)


def get_db_info(db_path=None):
    engine, target = resolve_database_target(db_path)
    if engine == "postgresql":
        host = (urlparse(target).hostname or "").lower()
        provider = "supabase" if "supabase" in host else "postgresql"
        return {"engine": "postgresql", "provider": provider, "persistent": True}
    return {"engine": "sqlite", "provider": "local_sqlite", "persistent": False}


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def adapt_sql(sql: str, engine: str) -> str:
    if engine != "postgresql":
        return sql
    # Escape any literal % before replacing ? placeholders with %s
    return sql.replace("%", "%%").replace("?", "%s")


def _connect_postgres(url: str):
    try:
        import psycopg
        from psycopg.rows import dict_row

        # prepare_threshold=None ensures compatibility with Supabase PgBouncer transaction pooler (port 6543)
        return psycopg.connect(url, row_factory=dict_row, connect_timeout=10, prepare_threshold=None), "psycopg3"
    except ImportError:
        pass

    try:
        import psycopg2
        from psycopg2.extras import RealDictCursor

        return psycopg2.connect(url, cursor_factory=RealDictCursor, connect_timeout=10), "psycopg2"
    except ImportError as exc:
        raise RuntimeError(
            "تم اكتشاف DATABASE_URL لكن لم يتم العثور على حزمة psycopg أو psycopg2. ثبّت psycopg[binary]."
        ) from exc


def _is_integrity_error(exc: Exception) -> bool:
    if isinstance(exc, sqlite3.IntegrityError):
        return True
    name = exc.__class__.__name__.lower()
    return "integrityerror" in name or "uniqueviolation" in name


class DBHandle:
    def __init__(self, conn, engine: str, driver: str):
        self.conn = conn
        self.engine = engine
        self.driver = driver

    def execute(self, sql: str, params=()):
        q = adapt_sql(sql, self.engine)
        cur = self.conn.cursor()
        cur.execute(q, params)
        return cur

    def executemany(self, sql: str, seq_of_params):
        q = adapt_sql(sql, self.engine)
        cur = self.conn.cursor()
        cur.executemany(q, seq_of_params)
        return cur

    def fetchone(self, sql: str, params=()):
        cur = self.execute(sql, params)
        try:
            return cur.fetchone()
        finally:
            cur.close()

    def fetchall(self, sql: str, params=()):
        cur = self.execute(sql, params)
        try:
            return cur.fetchall()
        finally:
            cur.close()

    def insert_returning_id(self, sql: str, params=()) -> int:
        if self.engine == "postgresql":
            q = sql.strip().rstrip(";") + " RETURNING id"
            cur = self.execute(q, params)
            try:
                row = cur.fetchone()
                return int(row["id"])
            finally:
                cur.close()
        cur = self.execute(sql, params)
        try:
            return int(cur.lastrowid)
        finally:
            cur.close()


@contextmanager
def get_connection(db_path=None):
    engine, target = resolve_database_target(db_path)
    if engine == "postgresql":
        conn, driver = _connect_postgres(target)
        handle = DBHandle(conn, "postgresql", driver)
    else:
        path = Path(target)
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 5000")
        handle = DBHandle(conn, "sqlite", "sqlite3")

    try:
        yield handle
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _schema_statements(engine: str):
    id_col = "SERIAL PRIMARY KEY" if engine == "postgresql" else "INTEGER PRIMARY KEY AUTOINCREMENT"
    num_col = "DOUBLE PRECISION" if engine == "postgresql" else "REAL"
    return [
        f"""
        CREATE TABLE IF NOT EXISTS projects (
            id {id_col},
            portal_token TEXT UNIQUE NOT NULL,
            title TEXT NOT NULL,
            client_name TEXT NOT NULL,
            client_email TEXT NOT NULL,
            agency_name TEXT NOT NULL DEFAULT 'ClientDock Studio',
            currency TEXT NOT NULL DEFAULT 'USD',
            deposit_percent INTEGER NOT NULL DEFAULT 50,
            revision_limit INTEGER NOT NULL DEFAULT 2,
            status TEXT NOT NULL DEFAULT 'pending_approval',
            summary TEXT NOT NULL DEFAULT '',
            deliverables_note TEXT NOT NULL DEFAULT '',
            signed_by TEXT,
            signed_at TEXT,
            created_at TEXT NOT NULL
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS milestones (
            id {id_col},
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            title TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            amount {num_col} NOT NULL DEFAULT 0,
            due_date TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'pending'
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS leads (
            id {id_col},
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            agency_size TEXT NOT NULL DEFAULT 'solo',
            plan_interest TEXT NOT NULL DEFAULT 'starter',
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS scope_scans (
            id {id_col},
            sample_preview TEXT NOT NULL,
            safety_score INTEGER NOT NULL,
            risk_level TEXT NOT NULL,
            flags_count INTEGER NOT NULL,
            created_at TEXT NOT NULL
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS audit_logs (
            id {id_col},
            project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE,
            action TEXT NOT NULL,
            actor TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """,
    ]


def init_db(db_path=None):
    with get_connection(db_path) as db:
        if db.engine == "sqlite":
            db.execute("PRAGMA journal_mode = WAL").close()
        for stmt in _schema_statements(db.engine):
            db.execute(stmt).close()


def seed_demo_data(db_path=None):
    try:
        return _seed_demo_data_inner(db_path)
    except Exception as exc:
        if _is_integrity_error(exc):
            return False
        raise


def _seed_demo_data_inner(db_path=None):
    with get_connection(db_path) as db:
        row = db.fetchone("SELECT COUNT(*) AS cnt FROM projects")
        if int(row["cnt"]) > 0:
            return False

        now = utc_now()

        # Demo Project 1: Pending Approval (English B2B SaaS Redesign)
        p1_id = db.insert_returning_id(
            """
            INSERT INTO projects (
                portal_token, title, client_name, client_email, agency_name,
                currency, deposit_percent, revision_limit, status, summary,
                deliverables_note, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "demo-nova-saas",
                "SaaS Conversion Redesign & Onboarding Flow",
                "NovaMetrics Inc.",
                "ops@novametrics.io",
                "ClientDock Studio",
                "USD",
                50,
                2,
                "pending_approval",
                "Complete landing page overhaul, interactive pricing calculator, and 3-step onboarding UI designed to boost trial-to-paid conversions.",
                "Figma design system, responsive HTML/CSS handoff, and 14-day post-launch QA support. Maximum 2 revision rounds included per milestone.",
                now,
            ),
        )
        db.executemany(
            """
            INSERT INTO milestones (project_id, title, description, amount, due_date, status)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (p1_id, "Discovery & Conversion Audit", "UX teardown, funnel map, and wireframe architecture.", 1200.0, "2027-01-05", "completed"),
                (p1_id, "High-Fidelity UI & Design System", "Desktop + mobile responsive layouts and component kit.", 2400.0, "2027-01-14", "in_progress"),
                (p1_id, "Frontend Handoff & QA Launch", "Production-ready templates, speed optimization, and launch check.", 1400.0, "2027-01-22", "pending"),
            ],
        ).close()
        db.execute(
            "INSERT INTO audit_logs (project_id, action, actor, created_at) VALUES (?, ?, ?, ?)",
            (p1_id, "تم إنشاء البوابة وإرسال العرض للعميل", "ClientDock Studio", now),
        ).close()

        # Demo Project 2: Approved & Signed (Arabic E-commerce Automation)
        p2_id = db.insert_returning_id(
            """
            INSERT INTO projects (
                portal_token, title, client_name, client_email, agency_name,
                currency, deposit_percent, revision_limit, status, summary,
                deliverables_note, signed_by, signed_at, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "demo-almanar-store",
                "بناء متجر إلكتروني وأتمتة الطلبات",
                "شركة المنار للتجارة الرقمية",
                "ceo@almanar-digital.com",
                "ClientDock Studio",
                "USD",
                50,
                2,
                "approved",
                "تطوير متجر سريع متوافق مع الجوال مع ربط إشعارات الطلبات الفورية ولوحة متابعة المخزون والفواتير.",
                "تسليم الكود المصدري بالكامل بعد سداد الدفعة النهائية مع جولتي تعديل مجانيتين وتدريب مصور للفريق.",
                "كريم المنصور — المدير التنفيذي",
                now,
                now,
            ),
        )
        db.executemany(
            """
            INSERT INTO milestones (project_id, title, description, amount, due_date, status)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (p2_id, "تصميم الواجهات وتجربة المستخدم", "صفحة رئيسية، صفحة منتج، وسلة شراء سريعة.", 900.0, "2027-01-03", "completed"),
                (p2_id, "البرمجة وربط إشعارات تيليغرام والفواتير", "تجهيز لوحة الإدارة وقاعدة البيانات والأتمتة.", 1600.0, "2027-01-12", "completed"),
                (p2_id, "الاختبار النهائي والإطلاق السحابي", "ضبط النطاق، شهادة SSL، وتسليم دليل التشغيل.", 700.0, "2027-01-18", "in_progress"),
            ],
        ).close()
        db.execute(
            "INSERT INTO audit_logs (project_id, action, actor, created_at) VALUES (?, ?, ?, ?)",
            (p2_id, "تم اعتماد العرض وتوقيعه إلكترونياً", "كريم المنصور — المدير التنفيذي", now),
        ).close()

        # Demo Lead
        db.execute(
            """
            INSERT INTO leads (name, email, agency_size, plan_interest, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            ("سارة العلي", "sara@pixelcraft.agency", "2-5", "agency", "مهتمة بتجربة بوابات العملاء لفريق التصميم.", now),
        ).close()
        return True


def _hydrate_project(db: DBHandle, row):
    if not row:
        return None
    project = dict(row)
    milestones = [
        dict(m)
        for m in db.fetchall(
            "SELECT * FROM milestones WHERE project_id = ? ORDER BY id ASC",
            (project["id"],),
        )
    ]
    logs = [
        dict(l)
        for l in db.fetchall(
            "SELECT * FROM audit_logs WHERE project_id = ? ORDER BY id DESC",
            (project["id"],),
        )
    ]
    total_amount = round(sum(float(m["amount"]) for m in milestones), 2)
    deposit_amount = round(total_amount * (int(project["deposit_percent"]) / 100.0), 2)
    completed_count = sum(1 for m in milestones if m["status"] == "completed")
    progress_percent = int(round((completed_count / len(milestones)) * 100)) if milestones else 0

    project["milestones"] = milestones
    project["audit_logs"] = logs
    project["total_amount"] = total_amount
    project["deposit_amount"] = deposit_amount
    project["progress_percent"] = progress_percent
    return project


def list_projects(db_path=None):
    with get_connection(db_path) as db:
        rows = db.fetchall("SELECT * FROM projects ORDER BY id DESC")
        return [_hydrate_project(db, r) for r in rows]


def get_project_by_id(project_id, db_path=None):
    with get_connection(db_path) as db:
        row = db.fetchone("SELECT * FROM projects WHERE id = ?", (project_id,))
        return _hydrate_project(db, row)


def get_project_by_token(portal_token, db_path=None):
    with get_connection(db_path) as db:
        row = db.fetchone("SELECT * FROM projects WHERE portal_token = ?", (portal_token,))
        return _hydrate_project(db, row)


def create_project(data, db_path=None):
    token = data.get("portal_token") or f"cd-{secrets.token_hex(4)}"
    now = utc_now()
    with get_connection(db_path) as db:
        project_id = db.insert_returning_id(
            """
            INSERT INTO projects (
                portal_token, title, client_name, client_email, agency_name,
                currency, deposit_percent, revision_limit, status, summary,
                deliverables_note, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending_approval', ?, ?, ?)
            """,
            (
                token,
                data["title"].strip(),
                data["client_name"].strip(),
                data["client_email"].strip(),
                data.get("agency_name", "ClientDock Studio").strip() or "ClientDock Studio",
                data.get("currency", "USD").strip() or "USD",
                int(data.get("deposit_percent", 50)),
                int(data.get("revision_limit", 2)),
                data.get("summary", "").strip(),
                data.get("deliverables_note", "").strip(),
                now,
            ),
        )

        for m in data.get("milestones", []):
            title = str(m.get("title", "")).strip()
            if not title:
                continue
            db.execute(
                """
                INSERT INTO milestones (project_id, title, description, amount, due_date, status)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    project_id,
                    title,
                    str(m.get("description", "")).strip(),
                    float(m.get("amount", 0) or 0),
                    str(m.get("due_date", "")).strip(),
                    str(m.get("status", "pending")).strip() or "pending",
                ),
            ).close()

        db.execute(
            "INSERT INTO audit_logs (project_id, action, actor, created_at) VALUES (?, ?, ?, ?)",
            (project_id, "إنشاء بوابة مشروع جديدة", data.get("agency_name", "ClientDock Studio"), now),
        ).close()
        return _hydrate_project(db, db.fetchone("SELECT * FROM projects WHERE id = ?", (project_id,)))


def add_milestone(project_id, title, description="", amount=0.0, due_date="", db_path=None):
    now = utc_now()
    with get_connection(db_path) as db:
        proj = db.fetchone("SELECT id FROM projects WHERE id = ?", (project_id,))
        if not proj:
            return None
        db.execute(
            """
            INSERT INTO milestones (project_id, title, description, amount, due_date, status)
            VALUES (?, ?, ?, ?, ?, 'pending')
            """,
            (project_id, title.strip(), description.strip(), float(amount or 0), due_date.strip()),
        ).close()
        db.execute(
            "INSERT INTO audit_logs (project_id, action, actor, created_at) VALUES (?, ?, ?, ?)",
            (project_id, f"إضافة مرحلة جديدة: {title.strip()}", "Agency", now),
        ).close()
        return _hydrate_project(db, db.fetchone("SELECT * FROM projects WHERE id = ?", (project_id,)))


def update_milestone_status(milestone_id, new_status, db_path=None):
    allowed = {"pending", "in_progress", "completed"}
    if new_status not in allowed:
        raise ValueError("Invalid milestone status")
    now = utc_now()
    with get_connection(db_path) as db:
        row = db.fetchone("SELECT * FROM milestones WHERE id = ?", (milestone_id,))
        if not row:
            return None
        db.execute("UPDATE milestones SET status = ? WHERE id = ?", (new_status, milestone_id)).close()
        db.execute(
            "INSERT INTO audit_logs (project_id, action, actor, created_at) VALUES (?, ?, ?, ?)",
            (row["project_id"], f"تحديث حالة المرحلة ({row['title']}) إلى {new_status}", "Agency", now),
        ).close()
        return _hydrate_project(db, db.fetchone("SELECT * FROM projects WHERE id = ?", (row["project_id"],)))


def sign_project(portal_token, signer_name, db_path=None):
    signer_name = signer_name.strip()
    if not signer_name:
        raise ValueError("Signer name is required")
    now = utc_now()
    with get_connection(db_path) as db:
        row = db.fetchone("SELECT * FROM projects WHERE portal_token = ?", (portal_token,))
        if not row:
            return None
        db.execute(
            """
            UPDATE projects
            SET status = 'approved', signed_by = ?, signed_at = ?
            WHERE portal_token = ?
            """,
            (signer_name, now, portal_token),
        ).close()
        db.execute(
            "INSERT INTO audit_logs (project_id, action, actor, created_at) VALUES (?, ?, ?, ?)",
            (row["id"], "اعتماد العرض والتوقيع الإلكتروني من العميل", signer_name, now),
        ).close()
        return _hydrate_project(db, db.fetchone("SELECT * FROM projects WHERE portal_token = ?", (portal_token,)))


def add_lead(name, email, agency_size="solo", plan_interest="starter", notes="", db_path=None):
    now = utc_now()
    with get_connection(db_path) as db:
        lead_id = db.insert_returning_id(
            """
            INSERT INTO leads (name, email, agency_size, plan_interest, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (name.strip(), email.strip(), agency_size.strip(), plan_interest.strip(), notes.strip(), now),
        )
        return dict(db.fetchone("SELECT * FROM leads WHERE id = ?", (lead_id,)))


def list_leads(db_path=None):
    with get_connection(db_path) as db:
        return [dict(r) for r in db.fetchall("SELECT * FROM leads ORDER BY id DESC")]


def save_scope_scan(sample_preview, safety_score, risk_level, flags_count, db_path=None):
    now = utc_now()
    with get_connection(db_path) as db:
        db.execute(
            """
            INSERT INTO scope_scans (sample_preview, safety_score, risk_level, flags_count, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (sample_preview[:140], int(safety_score), risk_level, int(flags_count), now),
        ).close()


def get_dashboard_stats(db_path=None):
    projects = list_projects(db_path)
    total_pipeline = round(sum(p["total_amount"] for p in projects), 2)
    approved_value = round(sum(p["total_amount"] for p in projects if p["status"] == "approved"), 2)
    with get_connection(db_path) as db:
        leads_count = int(db.fetchone("SELECT COUNT(*) AS cnt FROM leads")["cnt"])
        scans_count = int(db.fetchone("SELECT COUNT(*) AS cnt FROM scope_scans")["cnt"])
    return {
        "total_projects": len(projects),
        "approved_projects": sum(1 for p in projects if p["status"] == "approved"),
        "pending_projects": sum(1 for p in projects if p["status"] != "approved"),
        "total_pipeline": total_pipeline,
        "approved_value": approved_value,
        "leads_count": leads_count,
        "scans_count": scans_count,
    }


if __name__ == "__main__":
    init_db()
    seeded = seed_demo_data()
    info = get_db_info()
    stats = get_dashboard_stats()
    print(f"DB initialized (engine={info['engine']}, seeded={seeded}) -> Stats: {stats}")
