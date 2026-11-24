# Third-Party Notices and MediaPipe Attribution

## MediaPipe software

AXIS uses MediaPipe Tasks APIs. The MediaPipe source distribution is published under the Apache License, Version 2.0. The upstream `LICENSE` source is preserved locally; the upstream `NOTICE` path was checked separately and was not available:

- https://github.com/google-ai-edge/mediapipe/blob/master/LICENSE
- https://github.com/google-ai-edge/mediapipe/blob/master/NOTICE

## Gesture recognizer model asset

Tracked asset: `assets/gesture_recognizer.task`  
Source family: MediaPipe Gesture Recognizer  
Upstream download family used by the source: `https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/float16/latest/gesture_recognizer.task`  
Local SHA-256: `97952348CF6A6A4915C2EA1496B4B37EBABC50CBBF80571435643C455F2B0482`  
Model card: https://storage.googleapis.com/mediapipe-assets/gesture_recognizer/model_card_hand_gesture_classification_with_faireness_2022.pdf

## Evidence and redistribution status

The Hugging Face repository `litert-community/MediaPipe-GestureRecognizer` explicitly declares `apache-2.0` for the model artifact and reports:

- File: `gesture_recognizer.task`
- Size: 8,373,440 bytes
- SHA-256: `97952348cf6a6a4915c2ea1496b4b37ebabc50cbbf80571435643c455f2b0482`
- Local comparison: the tracked asset has the same SHA-256 and size.
- Repository: https://huggingface.co/litert-community/MediaPipe-GestureRecognizer

The repository includes the full upstream MediaPipe license text at [third_party/mediapipe/LICENSE](third_party/mediapipe/LICENSE). The upstream MediaPipe GitHub repository exposes `LICENSE`; its `NOTICE` path was checked and returned 404, so no missing `NOTICE` file has been invented or copied. If a future upstream release supplies a NOTICE file, preserve it alongside the license before redistribution.

The Google model card remains included as attribution/reference material by URL. The asset is now supported by explicit upstream model-repository license evidence and an exact local hash match. Final legal review is still recommended for any commercial or externally packaged release, especially for nested model components and any future asset revision.
