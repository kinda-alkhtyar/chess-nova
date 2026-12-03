# Chess Nova — المرحلة الثانية (v0.2.0)

الاسم الرسمي للمشروع Chess Nova، و[ملف المواصفات](promt.txt) هو المرجع الإلزامي مع اعتماد الاسم الجديد وفق طلب المستخدم. أُبقيت بنية المرحلة الأولى وتفضيلاتها وصفحاتها، وأُضيفت مباراة شطرنج محلية حقيقية.

## التشغيل

ثبّت Python 3.12 أو 3.13، ثم شغّل setup.bat وبعده run.bat، وافتح http://127.0.0.1:5000/play/local. أو نفّذ:

    python -m venv .venv
    .venv/Scripts/python -m pip install -r requirements-dev.txt
    Copy-Item .env.example .env
    .venv/Scripts/python -m flask --app run:app db upgrade
    .venv/Scripts/python run.py

يتحقق الخادم بواسطة python-chess من قانونية كل حركة ونتيجة المباراة. تتوفر قواعد التبييت والأخذ بالتجاوز والترقية والكش مات والبات والتعادل التلقائي وبالمطالبة أو الاتفاق. المؤقت والزيادة الزمنية محسوبان في الخادم. يمكن اللعب بالنقر والسحب واللمس، وحفظ المباراة واستعادتها في المتصفح نفسه، واستعراض الحركات، ونسخ FEN، واستيراد PGN وتصديره. توجد أربعة ثيمات وقطع SVG وأصوات اختيارية ووضع تركيز.

المباراة مرتبطة بجلسة المتصفح؛ حذف ملف تعريف الجلسة يمنع استعادة المباريات القديمة من الواجهة. المؤقت يستمر أثناء إغلاق الصفحة. الذكاء الاصطناعي والحسابات واللعب عبر الإنترنت مراحل لاحقة.

## التحقق

    .venv/Scripts/python -m pytest -q
    .venv/Scripts/python -m pip check
    .venv/Scripts/python -m flask --app run:app db check
    .venv/Scripts/python scripts/chess_browser_check.py

تحتاج فحوص المتصفح إلى Edge أو Chromium المثبّت عبر Playwright. لا تُرفع ملفات .env وقواعد البيانات المحلية وملفات instance و.venv ولقطات الفحص. راجع [حالة المشروع](PROJECT_STATUS.md).
