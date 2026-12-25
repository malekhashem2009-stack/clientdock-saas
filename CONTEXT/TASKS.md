# ClientDock — طابور المهام (Tasks)

- [x] المهمة 1: التحقق من حزم Python المطلوبة (Flask, Gunicorn) وتجهيز بيئة المشروع (.gitignore, .env.example, requirements.txt) وملف قاعدة البيانات `src/database.py` مع بيانات تجريبية واقعية.
- [x] المهمة 2: بناء محرك فحص العقود ونطاق العمل `src/scope_guard.py` (دعم عربي/إنجليزي، تقييم المخاطر، وكشف 8 ثغرات تعاقدية مع بنود بديلة جاهزة) واختباره.
- [x] المهمة 3: بناء السيرفر والـ REST API الكامل في `src/app.py` (إدارة المشاريع، المراحل، التوقيع الإلكتروني، فحص العقود، وحفظ طلبات الاشتراك/Waitlist).
- [x] المهمة 4: تصميم نظام الواجهات `src/static/css/style.css` و`src/static/js/app.js` وبناء صفحة الهبوط البيعية `src/templates/landing.html` مع حاسبة ROI ونموذج التسجيل.
- [x] المهمة 5: بناء لوحة التحكم `src/templates/dashboard.html`، بوابة العميل القابلة للمشاركة والتوقيع والطباعة `src/templates/portal.html`، وصفحة فاحص العقود `src/templates/guard.html`.
- [x] المهمة 6: كتابة وتشغيل اختبارات التكامل الشاملة `src/test_app.py` واختبار تشغيل السيرفر الفعلي محلياً للتأكد من خلو جميع الصفحات والـ APIs من أي أخطاء.
- [x] المهمة 7: إعداد حزمة الإطلاق والتسويق الكاملة وملفات النشر السحابي (`render.yaml`, `Procfile`) وتجميع المخرجات النهائية في `deliverables/` بما فيها `ClientDock_Release.zip`.
- [x] المهمة 8: تدقيق مستودع Git (تأكيد عدم تتبع .env أو قواعد البيانات أو السجلات)، توحيد الفرع إلى `main`، وفحص جاهزية `git` و`gh` والاتصال بـ GitHub.
- [x] المهمة 9: تحصين إعدادات الإنتاج لـ Render (`database.py`, `render.yaml`, `Procfile`)، إعادة الاختبارات، وتجهيز أو تنفيذ الرفع إلى GitHub مع خطوات النشر النهائية.
- [x] المهمة 10: حفظ مفتاح Render API محلياً بعزل تام عن Git، بناء سكربت `src/deploy_render.py`، إنشاء خدمة `clientdock-saas` على Render وبدء النشر التلقائي.
- [x] المهمة 11: متابعة حالة النشر على Render حتى تصبح Live، فحص الرابط الحي وجميع المسارات عبر HTTPS، وتحديث التوثيق والملخص النهائي.
- [x] المهمة 12: تحديث `requirements.txt` و`.env.example` وإعادة بناء `src/database.py` لدعم PostgreSQL/Supabase تلقائياً عبر `DATABASE_URL` مع الإبقاء على SQLite محلياً، وإظهار نوع المحرك بأمان في `/api/health`.
- [x] المهمة 13: كتابة اختبارات طبقة PostgreSQL/SQLite في `src/test_app.py` وتشغيلها بصرامة، تحديث دليل النشر و`ClientDock_Release.zip`، رفع التحديث إلى GitHub، والتحقق من تحديث النشر حياً على Render.
- [x] المهمة 14: بناء نظام حماية لوحة التحكم ومسارات الإدارة (`ADMIN_PASSWORD` + `src/templates/login.html` + زر تسجيل الخروج) وإضافة اختبارات الأمان في `src/test_app.py` وتشغيلها.
- [x] المهمة 15: ترقية `src/deploy_render.py` لإنشاء/ربط قاعدة PostgreSQL دائمة على Render وتوليد `ADMIN_PASSWORD` محلياً وضبط متغيرات البيئة على Render ثم تحديث الحزمة والرفع والنشر.
- [x] المهمة 16: متابعة اكتمال النشر على Render حتى يصبح `live`، والتحقق الفعلي عبر HTTPS من تفعيل PostgreSQL وحماية `/dashboard` وتسجيل الدخول وعمل المسارات العامة.
