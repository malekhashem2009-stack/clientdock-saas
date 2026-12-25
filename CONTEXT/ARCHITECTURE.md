# ClientDock — المعمارية وخطة التنفيذ (Architecture)

## التقنيات المختارة (خفيفة، سريعة، متوافقة مع Termux aarch64 والنشر السحابي)
- **Backend:** Python 3 + Flask + Gunicorn (للنشر الإنتاجي).
- **Database:** SQLite3 (مدمجة، صفر إعدادات، ملف `src/clientdock.db` مع بيانات ديمو جاهزة للاستعراض).
- **Frontend:** HTML5 + CSS3 عصري (Dark/Light SaaS Design System مخصص بدون تعقيد Build ثقيل) + Vanilla ES6 JavaScript.
- **Scope Guard Engine:** وحدة Python مستقلة (`src/scope_guard.py`) تدعم تحليل النصوص العربية والإنجليزية بقواعد تعاقدية دقيقة وتقييم مخاطرة (0–100).
- **Deployment:** `requirements.txt`, `Procfile`, `render.yaml`, `.env.example`, `.gitignore`.

## هيكلية الملفات
- `src/app.py`: تطبيق Flask الرئيسي (الصفحات + REST API).
- `src/database.py`: تهيئة SQLite + الجداول (projects, milestones, leads, audit_logs) + Seed Demo Data.
- `src/scope_guard.py`: محرك فحص العقود والملخصات واقتراح البنود الحامية.
- `src/templates/`:
  - `landing.html` (صفحة الهبوط والأسعار والـ ROI والتسجيل)
  - `dashboard.html` (لوحة تحكم الوكالة وإدارة البوابات)
  - `portal.html` (بوابة العميل القابلة للمشاركة والتوقيع والطباعة)
  - `guard.html` (أداة فحص العقود التفاعلية)
- `src/static/css/style.css` & `src/static/js/app.js`
- `src/test_app.py`: اختبارات آلية (Flask Test Client) لكل الميزات.
- `deliverables/`:
  - `01_GTM_Launch_Playbook.md` (خطة الإطلاق والتسعير وقنوات الاستحواذ)
  - `02_Marketing_Copy_and_Scripts.md` (نصوص Product Hunt, X, LinkedIn, Reddit, Cold Emails)
  - `03_Deploy_and_Monetize_Guide.md` (دليل النشر على Render وربط الدفع في 10 دقائق)
  - `ClientDock_Release.zip` (حزمة التطبيق الكاملة جاهزة للرفع الفوري)

## طبقة قاعدة البيانات المزدوجة (Dual Database Engine)
- يعمل `src/database.py` تلقائياً على **PostgreSQL / Supabase** عند ضبط متغير البيئة `DATABASE_URL` (يدعم `psycopg` v3 مع `prepare_threshold=None` للتوافق مع Supabase Pooler، و`psycopg2` كاحتياط)، ويعود تلقائياً إلى **SQLite3** محلياً وعند تمرير مسار ملف اختباري `db_path`.

## طبقة حماية لوحة التحكم (Admin Session Gate)
- يتم تفعيل قفل الجلسة تلقائياً عند ضبط متغير البيئة `ADMIN_PASSWORD` (مقارنة آمنة عبر `hmac.compare_digest` وكوكي جلسة `HttpOnly` + `SameSite=Lax`).
- المسارات المحمية: `/dashboard`، `/api/projects`، `/api/projects/*`، `/api/milestones/*`، و`GET /api/leads`.
- المسارات العامة المفتوحة للزوار والعملاء: `/`، `/guard`، `/api/scope-guard/*`، `/portal/<token>`، `/api/portal/<token>*`، `POST /api/leads`، و`/api/health`.
