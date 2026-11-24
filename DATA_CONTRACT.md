# عقد البيانات

## المخطط الحالي — 96 عموداً، غير معدّل

المخطط الحالي الذي تنتجه أداة الجمع هو:

| المجموعة | العدد | الأعمدة |
|---|---:|---|
| metadata | 5 | `participant_id`, `session_id`, `label`, `frame_id`, `timestamp_utc` |
| raw landmarks | 63 | `x0..x20`, `y0..y20`, `z0..z20` |
| engineered features | 28 | `classifier_feature_0..classifier_feature_27` |
| الإجمالي | 96 | — |

الـ 63 قيمة الخام تمثل 21 landmark × (x,y,z). ويجب أن تكون الخصائص الهندسية متوافقة مع `axis/classifier.py`.

## المخطط المقترح — 104 أعمدة، غير منفّذ

المخطط المقترح يضيف 8 أعمدة وصفية إلى المخطط الحالي، ولا يجوز تطبيقه في هذه المرحلة:

| الأعمدة الجديدة المقترحة | الغرض |
|---|---|
| `hand_present` | تمييز وجود اليد عن label `none` |
| `sample_status` | accepted/rejected/warmup |
| `rejection_reason` | سبب الرفض إن وجد |
| `warmup_frames_remaining` | توثيق فترة الاستقرار |
| `model_prediction` | تشخيص غير ملزم |
| `model_confidence` | تشخيص غير ملزم |
| `source_type` | real/synthetic/imported |
| `collector_version` | تتبع إصدار أداة الجمع |

يجب تحديث أدوات الجمع والتدريب والتقييم معاً عند اعتماد هذا التغيير. لا توجد حالياً أعمدة 104 في هذا baseline.

### Proposed 104-column field contract

The proposed extension is documented but not implemented. The 96 existing fields remain ordered as `metadata (5) → raw landmarks (63) → engineered features (28)`. Append these eight fields only after approval: `hand_present`, `sample_status`, `rejection_reason`, `warmup_frames_remaining`, `model_prediction`, `model_confidence`, `source_type`, `collector_version`.

`model_prediction` and `model_confidence` are diagnostic and must never replace the manual `label`. `source_type` must be one of `real`, `synthetic`, `imported`; `sample_status` must be one of `accepted`, `rejected`, `warmup`.

## قواعد ثابتة

- label اليدوي هو ground truth.
- `none` ليس مرادفاً لحالة عدم اكتشاف اليد.
- لا يُقصّ الإحداثيات تلقائياً.
- لا تُقبل قيم NaN أو Inf.

## Model interface contract

- Input: one row with exactly 28 classifier features in the order produced by `FeatureExtractor`.
- Runtime labels must match the approved gesture definitions and `classes_` stored in the model.
- Candidate models must declare model type (`svm` or `rf`), feature count, class labels, Python version, scikit-learn version, numpy version, training data revision, and split manifest.
- The baseline model is immutable during parallel development. Compatibility must be checked before loading a candidate.
