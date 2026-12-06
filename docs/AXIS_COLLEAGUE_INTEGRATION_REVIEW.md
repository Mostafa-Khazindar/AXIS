# AXIS Colleague Integration Review

تاريخ المراجعة: 2026-12-06  
النطاق: `AXIS_For_Colleague_Latest.zip` مقابل فرع `integration/axis-web`  
الحالة: **Read-only comparison؛ لم يتم استيراد أي ملف من الأرشيف**.

## ملخص تنفيذي

تم استخراج الأرشيف في مجلد مؤقت مستقل للمراجعة فقط. تم إنشاء local checkpoint tag قبل تعديل واجهة الويب. ملفات `axis/gestures.py` و`axis/classifier.py`، النموذج، وملفات البيانات الأساسية متطابقة مع المشروع الحالي. لذلك لا توجد توصية بتبديل model أو feature contract.

أهم فرق يحتاج قراراً مستقلاً هو تغيير Desktop في `axis/actions.py`: استخدام landmark 9 كـ palm anchor، تغيير adaptive smoothing، تغيير scroll wheel units، وإضافة `release_drag()`. هذه التغييرات قد تكون مفيدة، لكنها تغيّر السلوك الحالي ولم تُثبت بعد باختبارات parity أو benchmark؛ لذلك لم تُدمج.

## Comparison table

| File name | Existing implementation | Colleague implementation | Improvement or risk | Recommended action | Integration priority |
|---|---|---|---|---|---|
| `axis/gestures.py` | مطابق للأرشيف | مطابق | لا فرق سلوكي | لا إجراء؛ اعتباره source of truth | None |
| `axis/classifier.py` | مطابق للأرشيف | مطابق | لا فرق سلوكي | لا إجراء | None |
| `models/gesture_model.pkl` | موجود | نفس الملف | Model hash مطابق؛ لا توجد حاجة لاستبداله | الإبقاء على النموذج الحالي | None |
| `data/landmarks_sample.csv` | موجود | مطابق | Dataset hash مطابق؛ لا تغيير في feature contract | لا استيراد | None |
| `data/synthetic_samples.csv` | موجود | مطابق | Dataset hash مطابق؛ لا تغيير في labels أو columns | لا استيراد | None |
| `axis_config.json` | `detection_confidence: 0.70` | `detection_confidence: 0.60` | تغيير threshold قد يغيّر hand detection وruntime behavior | عدم الاستيراد؛ benchmark منفصل فقط بعد approval | P1 |
| `axis/actions.py` | Cursor filtering الحالي، scroll/zoom/drag safety، وbrowser controller موجودة | Palm anchor عند landmark 9، adaptive EMA مختلف، Windows wheel delta، `release_drag()` | Potential improvement للـ cursor drift وdrag cleanup، مع خطر regression في smoothing وscroll semantics | مراجعة function-level ثم port انتقائي مع tests؛ لا replace كامل | P1 |
| `axis/tracker.py` | MediaPipe pipeline الحالي وmodel lookup الحالي | Bundled model preference وlow-light CLAHE preprocessing | قد يحسن الإضاءة/offline startup، لكنه يضيف preprocessing وتكلفة CPU | تجربة منفصلة وقياس FPS/accuracy قبل أي دمج | P1 |
| `axis/kalman.py` | implementation الحالي مستخدم ضمن Desktop filtering | اختلاف في الأرشيف دون دليل parity | احتمال تغيير cursor dynamics | لا دمج قبل benchmark وtests | P2 |
| `tests/test_scroll_zoom_drag.py` | غير موجود كملف مستقل؛ safety coverage موجودة جزئياً في `tests/test_action_safety.py` وWeb controller tests | خمس اختبارات Desktop للـ scroll deadzone، zoom cleanup، palm anchor، auto-drag، وoffline recognizer | Genuine test-coverage candidate، لكنه يعتمد على private internals وpyautogui | Adapt tests إلى APIs الحالية؛ لا نسخ مباشر | P1 |
| `tests/test_cursor_filtering.py` | اختبارات cursor الحالية تستخدم index-tip fixture صريحاً | Fixture مبسط يضع جميع landmarks في نفس النقطة | قد يخفي landmark-specific behavior ويضعف test validity | الإبقاء على الاختبارات الحالية؛ مراجعة test design لاحقاً | P2 |
| `axis/interface.py` | Desktop Tk UI، settings، gating، lifecycle | نسخة Desktop مختلفة | Desktop-specific؛ لا يصلح كواجهة Web migration | لا دمج؛ استخدمه كمرجع سلوكي فقط | None |
| `evaluation/experiment_logger.py` | مطابق | مطابق | لا فرق | لا إجراء | None |
| `evaluation/analyze_study.py` و`evaluation/sus_questionnaire.py` | modules الحالية هي المرجع المعتمد | نسخ مختلفة | Risk of changing academic protocol or CSV semantics | مراجعة أكاديمية منفصلة؛ لا دمج الآن | P2 |
| `training/*` | scripts موجودة لكن ليست Web runtime | نسخ مختلفة لبعض scripts | قد تغيّر training/reproducibility assumptions | لا دمج ولا retraining | P3 |
| `assets/gesture_recognizer.task` | موجود | مطابق | asset hash/contents متوافقان | الإبقاء على asset الحالي | None |
| `docs/DATA_CONTRACT.md`, `docs/KNOWN_ISSUES.md`, guides وarchitecture HTML | بعض المستندات غير موجودة في unified repo | وثائق إضافية | Documentation only، وقد تحتوي سياقاً داخلياً | استيراد انتقائي بعد personal-data review؛ لا نشر Web artifact | P3 |

## Model وfeature compatibility

- `models/gesture_model.pkl` SHA-256 في الأرشيف والمشروع الحالي:
  `9d18b797b6035ad2f584a531c61e90ffb03975bc04b0d693a04f1308acaee480`.
- `data/landmarks_sample.csv` SHA-256 في الطرفين:
  `a11f1f0bf3ea74c527d8ae040c33ea40c837ad88dac887de863ad8cefd7b53f1`.
- `data/synthetic_samples.csv` SHA-256 في الطرفين:
  `12d9b2be3b9a9850a46980a2e67f06447f4dc3e85b20c74b9595681766f3445`.
- `axis/gestures.py` و`axis/classifier.py` متطابقان byte-for-byte. لا يوجد دليل على اختلاف class ordering أو 28-feature input contract.
- الاختلاف الوحيد الواضح في `axis_config.json` هو detection confidence؛ لم يتم تغيير الملف.

## تصنيف الملفات الإضافية

الملفات السبعة الموجودة في الأرشيف وغير الموجودة في unified repo هي وثائق أو test coverage:

- `AI_COLLABORATOR_HANDOVER.md`
- `AXIS_Interactive_Architecture.html`
- `CODE_EXPLANATION_GUIDE.md`
- `INTERVIEW_DEFENSE_GUIDE.md`
- `docs/DATA_CONTRACT.md`
- `docs/KNOWN_ISSUES.md`
- `tests/test_scroll_zoom_drag.py`

لم يتم نسخها. قبل أي استيراد يجب فحص personal information، private paths، credentials، وreferences إلى participant records. لا يجوز إدخال `data/*.csv` أو academic documents إلى public Web artifact حتى لو كانت متطابقة مع الملفات الموجودة.

## Navigation fix المنفذ

تم تعديل Web فقط لإضافة flow controls موحّدة في Participant Portal:

- `Introduction → Guide → Practice → Test → Survey`.
- Back/Next buttons مع progress indicator `n / 5`.
- consent gate يمنع التقدم من Introduction قبل camera acknowledgement، مع إبقاء Back إلى Introduction متاحاً.
- state `participantConsent` لا يُفقد عند التنقل بين الأقسام؛ `returnHome()` ما زال يعيد ضبطه صراحةً.
- labels وdirection تتغير مع `axis:langchange` لدعم Arabic RTL وEnglish LTR.
- عند مغادرة Practice يستمر lifecycle الآمن الموجود: camera stop، action reset، وdisable actions.

## Checkpoint وقرار الدمج

تم إنشاء local tag باسم `checkpoint/pre-navigation-colleague-review` على HEAD السابق للتعديل. هذا checkpoint محلي فقط ولم يتم push أو commit للتغييرات الجديدة. توصية المراجعة هي عدم دمج ملفات الزميل الآن؛ الموافقة المطلوبة لاحقاً يجب أن تكون function-level ومصحوبة بـ regression tests وقياسات.

## Phase 5 selective decision

بعد إعادة التحقق، تم قبول تحسين واحد فقط من فكرة اختبار الزميل:

- **Accepted:** في `axis/actions.py` أصبح `keyUp("ctrl")` داخل `finally` عند تنفيذ `zoom_mode`. هذا يمنع بقاء modifier key مضغوطاً عندما يفشل `pyautogui.scroll` بخطأ عام. تمت إضافة regression test مستقل في `tests/test_zoom_modifier_cleanup.py`. هذا تغيير safety-focused ولا يغير model أو thresholds أو gesture mappings.
- **Rejected for this phase:** palm-anchor replacement في cursor mapping. يغير نقطة التحكم من index tip إلى middle MCP ويحتاج benchmark قبل اعتماده، كما أنه يغير behavior الحالي.
- **Deferred:** Windows wheel-unit/scroll deadzone changes. تعتمد على OS semantics وتحتاج physical-camera validation وcross-platform tests.
- **Deferred:** low-light CLAHE preprocessing في `axis/tracker.py`. يغير input preprocessing ويضيف CPU cost، ولا توجد نتيجة FPS/accuracy تثبت فائدته.
- **Deferred:** `release_drag()` API وauto-drag refactor. current `_exit_modes()` وhand-loss/fail-safe cleanup يغطّيان release behavior؛ إضافة API عامة بلا caller مثبتة ستكون duplicate surface.
- **Not imported:** colleague full files, model, datasets, configuration, academic documents, and the broad `test_scroll_zoom_drag.py`. تم تكييف regression واحد فقط بدلاً من نسخ test يعتمد على private internals غير المتوافقة مع current implementation.

تم حل مشكلة البيئة دون تغيير dependencies أو حذف virtual environment. `axis-venv` يعمل باستخدام Python 3.12.10، و`pip check` لم يجد متطلبات مكسورة، كما نجحت اختبارات Desktop كاملة: **44/44 tests passed in 0.075 seconds**، متضمنة `tests/test_zoom_modifier_cleanup.py`. سبب الفشل السابق كان تشغيل system Python بدون project dependencies، وليس incompatibility في runtime أو Python version. هذه نتيجة automated testing ولا تغني عن physical-camera verification.

