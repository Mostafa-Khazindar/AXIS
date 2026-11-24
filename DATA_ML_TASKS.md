# مهام Developer A — Data/ML

## Scope for this baseline

هذه وثيقة مسؤوليات وبروتوكول مقترح فقط. لا تُنفذ Data Studio improvements أو إعادة التدريب في baseline.

## مملوك مباشرة

- `training/collect_landmarks.py`
- `training/extract_landmarks.py`
- `training/generate_sample_data.py`
- `training/train_classifier.py`
- `training/evaluate.py`
- البيانات الجديدة المعتمدة خارج مجلد المصدر أو في مخزن بيانات منفصل
- اختبارات مخطط CSV، جودة البيانات، التقسيم، التدريب، والتقييم

## ضوابط العمل

- لا يُستخدم `model_prediction` أو confidence لرفض label اليدوي أثناء الجمع.
- يجب فصل المشاركين والجلسات قبل التقسيم لمنع تسرب البيانات.
- لا يُستبدل النموذج الأساسي مباشرة؛ تحفظ النماذج المرشحة بأسماء وإصدارات مستقلة.
- تُحفظ التقارير والـ CSV التجريبية خارج المصدر المشترك.

## اختبارات مطلوبة

1. تحقق عدد الأعمدة والأنواع والقيم غير finite.
2. تحقق 21 landmark و28 feature.
3. تحقق عدم وجود تكرار بين train/validation/test.
4. تقييم accuracy وprecision وrecall وF1 ومصفوفة الالتباس.
5. توثيق إصدار Python وscikit-learn وnumpy وmediapipe.

## Proposed data collection protocol

- 14 participants: `P01`–`P14`.
- 8 classes: seven gestures (`open_palm`, `fist`, `point`, `peace`, `pinch`, `thumbs_up`, `ok_sign`) plus one negative class (`none`).
- Two sessions per participant: `S01`, `S02`.
- Three repetitions per class per session.
- Three seconds per repetition, sampled at five samples/second.
- Target maximum: `14 × 2 × 8 × 3 × 3 × 5 = 10,080` samples.
- Participant-based split: 10 participants for training, 2 for validation, 2 for testing. No participant may appear in more than one split.
- No raw image or video storage. Store only approved landmark/feature rows and minimum metadata required by the contract.

### Guided Data Studio and QC gates

The future Guided Data Studio must show participant/session/class/repetition state, warm-up state, sample count, and rejection reason. Data Quality Control must reject missing hands, invalid/non-finite landmarks, out-of-frame samples, duplicate rows, and contract violations. The manual label remains ground truth; model prediction/confidence is diagnostic only.

### ML workflow

Developer A owns cleaning and validation, participant/session splitting, leakage checks, SVM and Random Forest training, and comparison using accuracy, precision, recall, F1, confusion matrix, and per-class support. A candidate model is saved separately and never overwrites `models/gesture_model.pkl` without a reviewed compatibility report.
