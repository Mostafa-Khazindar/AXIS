# دليل الدمج

## Branch policy

The local baseline uses two development branches: `feature/data-ml` and `feature/application`. Each branch changes only its owned files. The shared baseline branch remains integration-only.

## الملفات المجمدة

لا تُعدّل دون موافقة المطورين:

- `axis/tracker.py`
- `axis/classifier.py`
- `axis/gestures.py`
- `axis/kalman.py`
- `axis_config.json`
- `requirements.txt`
- `models/gesture_model.pkl`
- عقد البيانات في `DATA_CONTRACT.md`

## نقاط التعارض المحتملة

| الملف/العقد | سبب التعارض |
|---|---|
| `main.py` | يربط التشغيل والتقييم والدراسة |
| `tracker.py` | يستخدمه runtime والجمع والتشخيص |
| `classifier.py` | يحدد 28 feature وتوافق النموذج |
| `gestures.py` | يحدد labels المشتركة |
| `requirements.txt` | يؤثر على التدريب والتشغيل وPyInstaller |
| `axis_config.json` | يربط labels بالأفعال والواجهة |
| `models/gesture_model.pkl` | تغيير النسخة يغير سلوك التطبيق |

## بروتوكول التسليم

1. يصف المطور التغيير والملفات المتأثرة.
2. يشغّل اختبارات مساره.
3. يرفق إصدار البيئة ونتائج الاختبار.
4. يفحص توافق العقد قبل الدمج.
5. لا تُدمج ملفات `logs/` أو `dist/` أو نتائج مولدة.

## Merge procedure

1. Start from the current baseline branch and confirm a clean working tree.
2. Make changes only on the assigned feature branch; do not edit frozen/shared files without review.
3. Run the branch acceptance checks in `ACCEPTANCE_CRITERIA.md` and record exact commands and results.
4. Review the diff and staged file list; reject datasets, personal information, caches, virtual environments, backups, and generated builds.
5. Merge one branch at a time into the baseline. Resolve conflicts by preserving the frozen contract, labels, 28-feature order, requirements, and baseline model.
6. Run integration tests after each merge: import/static checks, contract/schema checks, model-load compatibility check, launch smoke check, and the relevant Developer A/B acceptance suite.
7. If a conflict touches a frozen file, stop and obtain joint approval; never resolve by choosing one side blindly.

## Interface contracts

Developer A supplies validated feature rows, split manifests, metrics, and candidate-model metadata. Developer B consumes the stable feature order, labels, model format, and runtime mapping. Neither side may silently change these interfaces.

## ملاحظة Git

هذا baseline أُنشئ خارج المشروع الأصلي، والمشروع الأصلي لا يحتوي حالياً على `.git` أو `.gitignore`. يمكن تهيئة Git لاحقاً بعد مراجعة هذا المجلد.
