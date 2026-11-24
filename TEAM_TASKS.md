# AXIS Shared Baseline

هذا المجلد هو خط الأساس المشترك للتطوير المتوازي. تم إنشاؤه من نسخة مستقلة عن المشروع الأصلي الموجود في OneDrive. هذه المرحلة توثيقية وتنسيقية فقط؛ لا تتضمن تنفيذ ميزات Data Studio أو Application Engineering.

## قواعد عامة

- لا يُعدّل المشروع الأصلي الموجود داخل OneDrive من هذا المجلد.
- لا تُستبدل نسخة `models/gesture_model.pkl` الأساسية دون موافقة المطورين.
- لا تُغيّر واجهات `tracker` أو `classifier` أو مخطط البيانات أو أسماء الإيماءات دون موافقة مشتركة.
- لا تُضاف السجلات أو البيانات الحقيقية أو `build/` أو `dist/` إلى المصدر المشترك.
- كل مطور يملك اختبارات وحداته، ويجب أن يقدم أمر تشغيل ونتيجة قابلة لإعادة الإنتاج.
- لا يفتح المطور تعديلات خارج نطاقه، ولا يخلط participant data أو logs أو generated builds في commit.
- أي تغيير في عقد مشترك يحتاج موافقة المطورين وتحديث `DATA_CONTRACT.md` و`MERGE_GUIDE.md` في نفس التغيير.

## المساران

| المسار | المالك | النطاق |
|---|---|---|
| Data/ML | Developer A | جمع البيانات، Data Studio، التجهيز، التقسيم، التدريب، تقييم المصنف |
| Runtime/System | Developer B | واجهة AXIS، أفعال النظام، الأداء، الاختبارات الوظيفية والاستقرار، الموارد، تقييم المستخدم |

شرح مختصر بالعربية: Developer A مسؤول عن البيانات والتعلم الآلي، وDeveloper B مسؤول عن التطبيق والتكامل مع النظام. المصطلحات التقنية المعتمدة: Data Studio, Data Quality, Participant Split, SVM, Random Forest, FPS, Latency, CPU/RAM, HCI, SUS, Acceptance Criteria.

## Precise ownership

| Owner | Direct files/modules | Shared/frozen files |
|---|---|---|
| Developer A | `training/*.py`, ML/data tests, external dataset reports | `axis/classifier.py`, `axis/tracker.py`, `axis/gestures.py`, `DATA_CONTRACT.md`, baseline model |
| Developer B | `main.py`, `axis/interface.py`, `axis/actions.py`, `axis/logger.py`, `evaluation/*.py`, `RUN_*.bat`, runtime tests | `axis/tracker.py`, `axis/classifier.py`, `axis/gestures.py`, `axis/kalman.py`, `axis_config.json`, `requirements.txt`, baseline model |
| Shared review only | contract, labels, 28 features, dependencies, baseline model, packaging | No unilateral edits |

Do not modify the same file from both branches. If a task crosses a frozen boundary, stop and create a contract-change request before coding.

## نقطة التكامل

يُسلّم Developer A نموذجاً مرشحاً ونتائج تقييم موثقة دون استبدال النموذج الأساسي. يدمج Developer B النموذج فقط بعد مراجعة توافق labels، عدد الخصائص، وإصدار scikit-learn.
