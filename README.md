# ClientDock — Client Portals & Contract Scope Guard (Micro-SaaS)

منصة B2B متكاملة للوكالات الرقمية والفريلانسرز تجمع بين **بوابات العملاء القابلة للمشاركة والتوقيع الإلكتروني** و**فاحص ثغرات العقود ثنائي اللغة (عربي/إنجليزي)**.

## التشغيل المحلي (Termux / Linux / macOS)
~~~bash
pip install -r requirements.txt
PORT=5050 python3 src/app.py
~~~
ثم افتح المتصفح على:
- صفحة الهبوط البيعية: `http://127.0.0.1:5050/`
- لوحة تحكم الوكالة: `http://127.0.0.1:5050/dashboard`
- فاحص العقود المجاني: `http://127.0.0.1:5050/guard`
- بوابة عميل تجريبية: `http://127.0.0.1:5050/portal/demo-nova-saas`

## تشغيل الاختبارات
~~~bash
python3 -m unittest discover -s src -p "test_*.py" -v
~~~

## النشر السحابي السريع (Render)
ارفع المستودع إلى GitHub ثم اختر **New + → Blueprint** في Render؛ سيتم قراءة `render.yaml` تلقائياً وتشغيل التطبيق عبر Gunicorn خلال دقيقتين.
