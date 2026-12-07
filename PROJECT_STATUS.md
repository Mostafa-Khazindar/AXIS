> **[CURRENT STATUS UPDATE — READ FIRST](PRESENTATION_AND_DOCS_BRIEF.md):**
> This file below is an **archived December 2, 2026 baseline snapshot** (before automated tests and fixes were added). As of the latest branch (`fix/p0-web-and-desktop`), **59/59 unit tests pass**, all major Desktop bugs are fixed, NASA-TLX + stage benchmarking are implemented ([docs/EVALUATION_PLAN.md](docs/EVALUATION_PLAN.md)), and the `web/` browser plan is disregarded. Do not cite older statements below (such as "no automated tests in `tests/`") as current status.

# حالة المشروع عند إنشاء خط الأساس

## Baseline decision

هذه النسخة جاهزة كـ shared collaboration baseline، وليست نسخة feature-complete. لم تُنفذ تحسينات Data Studio أو مهام Application Engineering، ولم يُعاد تدريب النموذج أو بناء executable.

## مؤكد من التدقيق

- يوجد نموذج محفوظ في `models/gesture_model.pkl` بحجم يقارب 45 KB.
- المصدر يعتمد على 21 landmark و28 feature هندسية.
- توجد أداة جمع تحفظ 96 عموداً.
- توجد بيانات تجريبية حقيقية في المشروع الأصلي، لكنها مستبعدة من هذا baseline.
- لا توجد اختبارات آلية مستقلة داخل مجلد `tests/`.
- لا توجد CPU/RAM metrics داخل `axis/logger.py` حالياً.
- `AXIS.spec` يجمع MediaPipe وملفات DLL ويضم النموذج والإعدادات.

## تحذير توافق scikit-learn

النموذج محفوظ بصيغة pickle/joblib. إذا اختلف إصدار scikit-learn عن الإصدار الذي دُرّب به النموذج فقد يظهر تحذير أو يفشل التحميل أو تتغير النتائج. يجب تسجيل إصدار scikit-learn عند التدريب والتشغيل، وعدم استبدال النموذج الأساسي دون تحقق توافق.

## مخاطر تسرب البيانات

- التقسيم العشوائي على مستوى الصفوف قد يضع إطارات متجاورة من الشخص والجلسة نفسها في التدريب والاختبار.
- البيانات الصناعية ليست اختباراً مستقلاً للواقع.
- بيانات pilot مرتبطة بالمشارك والجلسة ويجب فصلها على مستوى participant/session.
- النتائج التاريخية العالية لا تثبت أداءً مستقلاً إذا استخدمت نفس المصدر أو صفوفاً مترابطة.

## مشكلات التعبئة المعروفة

- مجلد `dist` كبير ويحتوي تبعيات مكررة.
- `build` و`dist` نواتج مولدة وليست مصدرية.
- ملفات MediaPipe `.task` تُحصل عند الحاجة في `%USERPROFILE%\.axis`، وقد لا تكون موجودة على جهاز جديد.
- `AXIS.spec` يضم ملف `.task` اختيارياً إذا كان موجوداً، لذلك يجب توفيره أو توثيق طريقة الحصول عليه عند إعداد جهاز جديد.
- تم تضمين `assets/gesture_recognizer.task` في هذا baseline. على جهاز جديد يمكن نسخه إلى `%USERPROFILE%\\.axis`، أو ترك `tracker.py` ينزله تلقائياً من رابط MediaPipe الرسمي عند توفر الشبكة.
- لا توجد نسخة `hand_landmarker.task` في البيئة الحالية؛ سيحاول `tracker.py` تنزيلها عند الحاجة.
- تشخيصات MediaPipe الحالية تحتوي عدة builds تجريبية ولا ينبغي وضعها في توزيع المصدر.

## حالة هذا baseline

تم نسخ المصدر الأساسي والنموذج والإعدادات فقط. لم تُنسخ البيانات الحقيقية، السجلات، نتائج التقييم المولدة، النسخ الاحتياطية، caches، أو builds.

## Required compatibility note

البيئة المرجعية تستخدم scikit-learn 1.9.0، بينما ظهر تحذير توافق عند التعامل مع بيئة 1.9.1. لا يُستنتج من ذلك أن النموذج غير صالح؛ يجب إعادة اختبار التحميل والنتائج في نفس الإصدار الذي أُنشئ به النموذج قبل أي اعتماد.

## Verified environment update

تم توثيق بيئة Python 3.12.10 التي تم التحقق منها يدويًا في `ENVIRONMENT_VERIFIED.md`. اجتاز الفحص اليدوي `pip check` حسب إفادة المالك. لم يتم تثبيت أو إزالة أو ترقية أي حزمة.

## Reproducibility blockers

- تعذر على جلسة Codex السابقة فحص البيئة خارج sandbox؛ وقد استُبدلت هذه المعلومة بإفادة المالك اليدوية الموثقة في `ENVIRONMENT_VERIFIED.md`.
- launch scripts تستخدم `.venv` محليًا أو `python` من PATH ولا تثبت dependencies تلقائيًا.
- يلزم التحقق من ترخيص وإمكانية إعادة توزيع MediaPipe task assets؛ التفاصيل في `THIRD_PARTY_NOTICES.md`.

## Phase 1 runtime safety update — 2 December 2026

تم تنفيذ تدقيق مسار التشغيل وتحسينات السلامة في commit `56a4895`:

- تم **تنفيذ** بوابة dispatch مرتبطة بهوية tracker و`frame_id`، مع إعادة ضبط آمنة عند restart وتنظيف مستقل عند فقدان اليد.
- تم **تنفيذ** fail-safe latch في action executor، مع إعادة المحاولة الآمنة لتحرير زر الفأرة والمعدلات، وإيقاف drag بعد الاستثناء.
- تم **التحقق** يدوياً من الكاميرا والتتبع وOpen Palm وemergency fail-safe، كما تم اجتياز 4 اختبارات آلية دون فشل.
- تم **اعتماد** العمل في commit `56a4895`، ويشمل فقط `axis/actions.py` و`axis/interface.py` وملفي الاختبار الجديدين.
- بقيت تعديلات classifier والـ scroll rewrite وتعديلات التقييم والتجميع **غير ملتزمة**، ولم تُضمّن في commit Phase 1.
- تبقى gesture stability وcursor drift وscroll وzoom وdrag exposure وcustomisation **مؤجلة** إلى Phase 2.

التفاصيل الأكاديمية الكاملة في [`docs/development_reports/PHASE1_RUNTIME_SAFETY_REPORT.md`](./docs/development_reports/PHASE1_RUNTIME_SAFETY_REPORT.md).
