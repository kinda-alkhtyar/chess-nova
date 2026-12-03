# Chess Nova — المرحلة الرابعة (0.4.0)

يتبع المشروع [المواصفات الإلزامية](promt.txt)، مع اعتماد Chess Nova اسماً رسمياً. بقي اللعب المحلي واللعب ضد الحاسوب وكل وظائف المراحل السابقة. أضافت Phase 04 حسابات المستخدمين والملفات الشخصية والأصدقاء والخصوصية وسجل المباريات المرتبط بالحساب.

## التشغيل المحلي

على Windows مع Python 3.12 أو 3.13 شغّل setup.bat ثم run.bat، وافتح http://127.0.0.1:5000. أو يدوياً:

    python -m venv .venv
    .venv/Scripts/python -m pip install -r requirements-dev.txt
    Copy-Item .env.example .env
    .venv/Scripts/python -m flask --app run:app db upgrade
    .venv/Scripts/python run.py

أنشئ حساباً من /account/register، أو العب كزائر دون حساب. عند إنشاء الحساب أو الدخول، تُربط مباريات جلسة الزائر الحالية بالحساب. توفر لوحة اللاعب سجلاً وروابط استكمال المباريات وإحصاءات اللعب ضد الحاسوب. تتوفر طلبات الصداقة والبحث والحظر والإشعارات والبلاغات والملف الشخصي والصورة والخصوصية باللغة العربية والإنجليزية مع أربعة ثيمات.

## الإنتاج وRender

يجهز render.yaml خدمة ويب Gunicorn واحدة وتطبيق الترحيلات عند البدء. يلزم APP_ENV=production وSECRET_KEY طويل وDATABASE_URL لقاعدة PostgreSQL **مستمرة**. يرفض التطبيق SQLite في الإنتاج. تُحفظ بيانات المستخدم والصور في قاعدة البيانات لا ملفات Render المؤقتة. لا ينشئ المشروع قاعدة مدفوعة. قاعدة Render المجانية تنتهي بعد 30 يوماً؛ اختر قاعدة مستمرة قبل قبول مستخدمين فعليين. استعادة كلمة المرور تحتاج SMTP_HOST وSMTP_FROM وخيارات اعتماد البريد عند الحاجة. لم يُختبر نشر Render أو PostgreSQL أو إرسال بريد حقيقي في هذه البيئة.

## الفحص

    .venv/Scripts/python -m pytest -q
    .venv/Scripts/python -m pip check
    .venv/Scripts/python -m flask --app run:app db check
    .venv/Scripts/python scripts/chess_browser_check.py
    .venv/Scripts/python scripts/ai_browser_check.py
    .venv/Scripts/python scripts/accounts_browser_check.py

يتطلب Playwright متصفح Edge أو Chromium. راجع [تفاصيل Phase 04](docs/PHASE04_ACCOUNTS_AR.md) و[حالة المشروع](PROJECT_STATUS.md). اللعب عبر الشبكة وELO في مراحل لاحقة.
