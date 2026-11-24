# مهام Developer B — Runtime/System

هذه وثيقة تخطيط واختبار فقط؛ لا تُنفذ مهام Developer B في هذه المرحلة.

## مملوك مباشرة

- `main.py`
- `axis/interface.py`
- `axis/actions.py`
- `axis/logger.py`
- `evaluation/experiment_logger.py`
- `evaluation/sus_questionnaire.py`
- `evaluation/analyze_study.py`
- `RUN_*.bat`
- اختبارات الواجهة، الأفعال، الأداء، الاستقرار، ومراقبة CPU/RAM

## اختبارات مطلوبة

1. تشغيل التطبيق مع كاميرا حقيقية.
2. اختبار كل label مع الواجهة والأفعال.
3. قياس FPS وlatency وCPU وRAM عبر جلسة ثابتة.
4. اختبار بدء/إيقاف الكاميرا وفقدان اليد وإعادة الاتصال.
5. اختبار عدم تنفيذ أفعال النظام عند الحالات غير الصالحة.
6. تشغيل دراسة المستخدم وSUS مع حفظ النتائج خارج المصدر المشترك.

## Verified manual observations

- **BUG-001:** Open Palm is recognized and mouse control appears enabled, but the Windows mouse cursor does not move. Root cause is not yet verified.
- **PERF-001:** The main application displayed 15 FPS during one observation, below the project target of 20 FPS. This is not a controlled performance benchmark.
- **TEST-001:** All gesture commands require systematic functional testing.

Required future evidence: reproduce BUG-001 with OS permissions and action logs; measure FPS/latency/CPU/RAM using a controlled protocol; and execute every gesture mapping with positive, negative, and fail-safe cases.

## لا تغيّر دون مراجعة مشتركة

`axis/tracker.py` و`axis/classifier.py` و`axis/gestures.py` و`axis/kalman.py` و`axis_config.json` و`requirements.txt`.
