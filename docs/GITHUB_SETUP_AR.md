# تجهيز الرفع إلى GitHub

المصدر محفوظ على الفرع main، وملفات .gitignore و.gitattributes وGitHub Actions موجودة. لم يُنشأ مستودع بعيد ولم يُنفذ push. لا حاجة إلى رفع ZIP أو البيئة الافتراضية أو قاعدة بيانات التشغيل.

1. أنشئ مستودع GitHub فارغاً بالحساب والخصوصية المناسبين. لا تضف README من GitHub إلى المستودع الجديد لأن المصدر المحلي يحتويه بالفعل.
2. من مجلد المشروع، استبدل OWNER وREPOSITORY بالقيم الصحيحة:

    git remote add origin https://github.com/OWNER/REPOSITORY.git
    git push -u origin main

3. سجّل الدخول عبر Git Credential Manager عند الطلب؛ لا تضع token داخل عنوان remote أو الملفات.
4. راجع تبويب Actions بعد الرفع. ملف الاختبارات يشغّل pip check وترحيلات القاعدة وPytest على Python 3.12 و3.13. نتائج CI لن تكون مؤكدة قبل تشغيلها فعلياً على GitHub.

للمراجعة المحلية قبل الرفع:

    git status --short
    git log -1 --oneline
    git ls-files

يجب ألا تشمل الملفات المتتبعة .env أو .env.production أو instance/ أو .venv/ أو قواعد *.db و*.sqlite أو مفاتيح خاصة. .env.example قالب إعداد بلا أسرار حقيقية. تعليمات التشغيل في README_AR.md وحدود المرحلة في PROJECT_STATUS.md.
