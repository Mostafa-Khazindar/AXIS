# Model Serialization Compatibility

## Verified facts

- The baseline model is [models/gesture_model.pkl](models/gesture_model.pkl) and must not be replaced or retrained.
- The project has recorded a scikit-learn 1.9.0 versus 1.9.1 serialization compatibility warning.
- The manually verified working environment uses scikit-learn 1.9.1.
- No model-load comparison was run in this preparation because package operations and runtime changes are out of scope.

## Safe compatibility policy

1. Preserve the baseline model byte-for-byte.
2. Use a dedicated environment with the original training scikit-learn version 1.9.0 when exact historical reproduction is required.
3. Treat scikit-learn 1.9.1 as **conditionally usable only after a model-load smoke test and prediction comparison** against the 1.9.0 environment.
4. Record warning output, model-load result, class labels, feature count, and representative predictions; do not suppress the warning silently.
5. Do not retrain, reserialize, convert, or overwrite the baseline model as a compatibility workaround.

## Required manual test

In each environment, load the model through the existing classifier path, verify successful deserialization, verify the expected 28-feature input and class labels, and compare predictions on the same fixed, non-participant fixture. Keep all generated reports outside the repository.
