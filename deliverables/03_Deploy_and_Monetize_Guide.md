> **الحالة: منشور ومحصّن ويعمل حياً على Render!**
> **الرابط المباشر:** `https://clientdock-saas-383s.onrender.com`
> **معرّف الخدمة:** `srv-dcncnhvb9u1s73boubig`

# ClientDock — دليل النشر السحابي والحماية وقاعدة البيانات الدائمة

المستودع الرسمي على GitHub: `https://github.com/malekhashem2009-stack/clientdock-saas`

## 1. حماية لوحة التحكم (`/dashboard` ومسارات الإدارة)
- عند ضبط متغير البيئة `ADMIN_PASSWORD` في Render، يتم قفل `/dashboard` و`/api/projects*` و`/api/milestones*` و`GET /api/leads` تلقائياً بصفحة تسجيل دخول محمية (`/login`) وجلسة `HttpOnly` آمنة.
- تبقى الصفحة الرئيسية `/` وفاحص العقود `/guard` وروابط بوابات العملاء `/portal/<token>` ونموذج التسجيل `POST /api/leads` مفتوحة للزوار والعملاء.
- كلمة مرور الإدارة المولّدة محفوظة محلياً بأمان داخل ملف `.env` (معزول عن Git) ويمكنك تغييرها في أي وقت من لوحة Render ← **Environment** ← `ADMIN_PASSWORD`.

## 2. قاعدة البيانات الدائمة (PostgreSQL / Supabase)
- يعمل `src/database.py` تلقائياً على **PostgreSQL** فور توفر متغير `DATABASE_URL` (مربوط تلقائياً بقاعدة `clientdock-db` على Render أو أي رابط Supabase Pooler).
- يعمل تلقائياً على **SQLite** في التطوير والاختبارات المحلية بدون أي إعدادات إضافية.

## 3. تخصيص الهوية وروابط الدفع
من تبويب **Environment** في خدمة `clientdock-saas` على Render:
- `AGENCY_NAME`: اسم وكالتك أو علامتك التجارية.
- `STRIPE_PAYMENT_LINK_STARTER`: رابط دفع خطة Starter ($29/mo).
- `STRIPE_PAYMENT_LINK_AGENCY`: رابط دفع خطة Agency ($79/mo).

## 4. التشغيل المحلي وإعادة النشر التلقائي
~~~bash
cd ~/Desktop/work/CLIENTS/ClientDock
PORT=5050 python3 src/app.py
python3 src/deploy_render.py provision-prod
~~~
