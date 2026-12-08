# AXIS — Project 2 Evaluation & User Testing Plan

خطة تقييم منظمة لمشروع التخرج الثاني (GP2) تقارن أداء النظام عبر 3 مراحل وتجمع بيانات المستخدمين وفق معايير المشروع الأول (GP1).

---

## 1. Three Evaluation Stages — المراحل الثلاث للتقييم

| المرحلة | الوصف | كيفية القياس في الكود |
|---|---|---|
| **Stage 1 — Baseline (Before Training)** | خط الأساس بالقواعد الهندسية فقط بدون نموذج تعلّم آلي مدرب (`FallbackRuleClassifier`) | `python -m evaluation.compare_stages --data data/<real_test>.csv` |
| **Stage 2 — After Training** | النموذج المدرب (`models/gesture_model.pkl`) مع التصنيف الهجين والتأكيد الزمني (`hold_frames=4`) | `python -m evaluation.compare_stages --data data/<real_test>.csv --output evaluation/results/stage_comparison.json` |
| **Stage 3 — Real-World User Evaluation** | تجربة حقيقية مع المشاركين لقياس السرعة والدقة وسهولة الاستخدام (SUS + NASA-TLX) | `RUN_TESTER_STUDY.bat` (أو `python -m evaluation.experiment_logger`) |

> **Academic Caution / تنبيه مهم للبيانات:**
> لا تعتمد أرقام `100% Accuracy` الناتجة عن البيانات الاصطناعية (`synthetic_samples.csv`) كنتيجة نهائية؛ يجب تسجيل مجموعة اختبار حقيقية مستقلة عبر `python -m training.collect_landmarks` وتقييمها بمقارنة عادلة بين المرحلتين.

---

## 2. Two-Phase User Testing Protocol — بروتوكول تجربة المشاركين

### Phase 1 — Controlled Testing (اختبار موحد)
- تنفيذ نفس المهام لجميع المشاركين: **تحريك المؤشر (Pointing)**، **النقر (Click)**، **التمرير (Scroll)**، **السحب والإفلات (Drag & Drop)** باستخدام الماوس التقليدي وAXIS بترتيب متبادل (Counterbalanced).
- يتم تسجيل المدة الزمنية (TCT)، طول المسار، كفاءة المسار، ومؤشر الاهتزاز، والأخطاء تلقائيًا في `evaluation/tester_logs_v2/study_summary.csv`.

### Phase 2 — Free Exploration (تجربة حرة)
- يختار المشارك ما يفضله من: **Paint** (رسم/تغيير لون) أو **Word** (اختيار/تنسيق عناوين واضحة) أو **Web Browsing** (تمرير وتكبير) أو **Application Switching** (`Alt+Tab`).
- تُسجل الملاحظات والتفضيلات بشكل منفصل عن المرحلة الأولى.

### Post-Test Survey — الاستبيان البعدي (SUS + NASA-TLX)
- مباشرة بعد التجربة يفتح زر **Post-Test Survey** في نافذة الاختبار ليملأ المشارك:
  1. **System Usability Scale (SUS)** — 10 أسئلة (النتيجة من 100، الهدف `>= 70`).
  2. **Raw NASA-TLX Workload** — 6 مقاييس للحمل الذهني والبدني والزمني والأداء والجهد والإحباط (0–100).

### الفصل الصارم بين تدريب النموذج وتدريب/تأقلم المستخدم (No Data Leakage)
- **تدريب النموذج بالبيانات (Stage 2 — ML Training):** تدريب المصنّف (`models/gesture_model.pkl`) على بيانات المعالم الموصوفة، ويُقاس بـ Accuracy وMacro F1 وConfusion Matrix.
- **تدريب/تأقلم المستخدم (Stage 3 — HCI Learnability):** شرح وتجربة الإشارات للمشارك قبل بدء الاختبار الموقّت (الهدف `<= 5 minutes`)، ويُقاس بوقت التعلّم وسرعة الإنجاز والأخطاء وSUS وNASA-TLX.
- **قاعدة منع تسرب البيانات:** تجربة المشاركين تقييمٌ للنظام وليست إعادة تدريب تلقائي عليه؛ وإذا جُمعت بيانات حقيقية لاحقًا لإعادة التدريب (`training/collect_landmarks.py`) فيُفصل التدريب عن الاختبار على **مستوى المشارك/الشخص** بالكامل.

---

## 3. Target Benchmarks (Project 1 Specs) — الأهداف المرجعية

| Metric | Target |
|---|---|
| Recognition Accuracy | `>= 90%` |
| End-to-End Latency | `<= 100 ms` |
| Processing Rate | `>= 20 FPS` |
| System Usability Scale (SUS) | `>= 70 / 100` |
| Learnability | `<= 5 minutes` |
| NASA-TLX | Low to Moderate workload |

---

## 4. Windows SmartScreen Workaround — حل رسالة `"Windows protected your PC"`

رسالة `"Windows protected your PC — Don't run"` هي إجراء طبيعي من **Windows SmartScreen** لأي تطبيق غير موقّع رقميًا بشهادة تجارية، وليست خطأً برمجيًا في AXIS. لتفاديها مع المشاركين:

1. **التجربة الحضورية (الأفضل):** شغّل النظام للمشارك مباشرة من جهازك أو من مجلد منسوخ عبر USB / `git clone` باستخدام `RUN_AXIS.bat` أو `python main.py` (لا يضع Windows علامة التحميل من الإنترنت، فلا تظهر الرسالة).
2. **عند إرسال ملف `.zip` للتحميل:** اطلب من المشارك قبل فك الضغط عمل: **كليك يمين على ملف `.zip` ← Properties ← وضع علامة ✓ على Unblock ← OK ← ثم فك الضغط**، أو عند ظهور النافذة الزرقاء الضغط على **More info ← Run anyway**.
