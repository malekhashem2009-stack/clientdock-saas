> **الحالة: منشور ويعمل حياً على Render!**
> **الرابط المباشر:** `https://clientdock-saas-383s.onrender.com`
> **معرّف الخدمة:** `srv-dcncnhvb9u1s73boubig`

# ClientDock — دليل النشر السحابي وربط Supabase/PostgreSQL وتفعيل الدفع

المستودع الرسمي على GitHub: `https://github.com/malekhashem2009-stack/clientdock-saas` (النشر التلقائي مفعّل على فرع `main`).

## 1. تفعيل الحفظ الدائم للبيانات عبر Supabase / PostgreSQL (دقيقتان)
يدعم `src/database.py` التحوّل التلقائي إلى **PostgreSQL / Supabase** بمجرد ضبط متغير البيئة `DATABASE_URL`، مع الإبقاء على **SQLite** تلقائياً للتطوير والاختبار المحلي:
1. افتح مشروعك في **Supabase** ← **Connect** ← اختر **Transaction pooler** (منفذ `6543`) أو **Session pooler** (منفذ `5432`) وانسخ رابط الاتصال `postgresql://...` (واستبدل `[YOUR-PASSWORD]` بكلمة مرور قاعدة البيانات).
2. افتح خدمة `clientdock-saas` في **Render** ← تبويب **Environment** ← أضف المتغير:
   - **Key:** `DATABASE_URL`
   - **Value:** رابط اتصال Supabase (سيضيف التطبيق `sslmode=require` تلقائياً ويعطّل `prepare_threshold` للتوافق مع PgBouncer).
3. اضغط **Save Changes** وسيُعيد Render التشغيل تلقائياً وينشئ الجداول الخمسة (`projects`, `milestones`, `leads`, `scope_scans`, `audit_logs`) وبيانات الديمو الأولية داخل Supabase.
4. افتح `https://clientdock-saas-383s.onrender.com/api/health` وتأكد أن قسم `"database"` يعرض:
   `{"engine": "postgresql", "provider": "supabase", "persistent": true}`.

## 2. تخصيص الهوية وروابط الدفع (من Environment Variables في Render)
بدون تعديل الكود، حدّث المتغيرات التالية داخل إعدادات الخدمة في Render:
- `AGENCY_NAME`: اسم وكالتك أو علامتك التجارية.
- `STRIPE_PAYMENT_LINK_STARTER`: رابط دفع خطة Starter ($29/mo).
- `STRIPE_PAYMENT_LINK_AGENCY`: رابط دفع خطة Agency ($79/mo).

## 3. التشغيل والاختبار المحلي (SQLite تلقائياً)
~~~bash
cd ~/Desktop/work/CLIENTS/ClientDock
PORT=5050 python3 src/app.py
python3 -W error::ResourceWarning -m unittest discover -s src -p "test_*.py" -v
~~~
