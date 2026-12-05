// AXIS W2 browser feature contract.
// This mirrors axis/classifier.py without changing the desktop implementation.

export const LANDMARK_COUNT = 21;
export const CLASS_LABELS = [
  'fist', 'none', 'ok_sign', 'open_palm',
  'peace', 'pinch', 'point', 'thumbs_up',
];

const WRIST = 0;
const THUMB_CMC = 1;
const THUMB_MCP = 2;
const THUMB_IP = 3;
const THUMB_TIP = 4;
const INDEX_MCP = 5;
const INDEX_PIP = 6;
const INDEX_TIP = 8;
const MIDDLE_MCP = 9;
const MIDDLE_PIP = 10;
const MIDDLE_TIP = 12;
const RING_MCP = 13;
const RING_PIP = 14;
const RING_TIP = 16;
const PINKY_MCP = 17;
const PINKY_PIP = 18;
const PINKY_TIP = 20;

function distance(a, b) {
  return Math.sqrt(
    (a[0] - b[0]) ** 2 +
    (a[1] - b[1]) ** 2 +
    (a[2] - b[2]) ** 2,
  );
}

function angleBetween(v1, v2) {
  const n1 = Math.hypot(v1[0], v1[1], v1[2]);
  const n2 = Math.hypot(v2[0], v2[1], v2[2]);
  if (n1 === 0 || n2 === 0) return 0;
  const cosine = Math.max(-1, Math.min(1,
    (v1[0] * v2[0] + v1[1] * v2[1] + v1[2] * v2[2]) / (n1 * n2),
  ));
  return Math.acos(cosine);
}

export function extractFeatures(landmarks) {
  if (!Array.isArray(landmarks) || landmarks.length !== LANDMARK_COUNT) {
    throw new Error('Exactly 21 landmarks are required.');
  }

  const handSize = Math.max(distance(landmarks[WRIST], landmarks[MIDDLE_MCP]), 1e-6);
  const tips = [THUMB_TIP, INDEX_TIP, MIDDLE_TIP, RING_TIP, PINKY_TIP];
  const mcps = [THUMB_CMC, INDEX_MCP, MIDDLE_MCP, RING_MCP, PINKY_MCP];
  const features = [];

  for (const tip of tips) features.push(distance(landmarks[tip], landmarks[WRIST]) / handSize);
  for (let i = 0; i < tips.length; i += 1) {
    features.push(distance(landmarks[tips[i]], landmarks[mcps[i]]) / handSize);
  }

  const wrist = landmarks[WRIST];
  for (let i = 0; i < tips.length; i += 1) {
    for (let j = i + 1; j < tips.length; j += 1) {
      features.push(angleBetween(
        landmarks[tips[i]].map((v, k) => v - wrist[k]),
        landmarks[tips[j]].map((v, k) => v - wrist[k]),
      ));
    }
  }

  const xs = landmarks.map((p) => p[0]);
  const ys = landmarks.map((p) => p[1]);
  const width = Math.max(...xs) - Math.min(...xs);
  const height = Math.max(...ys) - Math.min(...ys);
  features.push(height > 1e-6 ? width / height : 0);

  features.push(angleBetween(
    landmarks[MIDDLE_MCP].map((v, k) => v - landmarks[WRIST][k]),
    [0, -1, 0],
  ));

  features.push(angleBetween(
    landmarks[THUMB_TIP].map((v, k) => v - landmarks[THUMB_CMC][k]),
    landmarks[INDEX_TIP].map((v, k) => v - landmarks[INDEX_MCP][k]),
  ));

  const pips = [THUMB_MCP, INDEX_PIP, MIDDLE_PIP, RING_PIP, PINKY_PIP];
  for (let i = 0; i < tips.length; i += 1) {
    const v1 = landmarks[pips[i]].map((v, k) => v - landmarks[mcps[i]][k]);
    const v2 = landmarks[tips[i]].map((v, k) => v - landmarks[pips[i]][k]);
    features.push(angleBetween(v1, v2));
  }

  if (features.length !== 28 || features.some((v) => !Number.isFinite(v))) {
    throw new Error('Feature extraction produced an invalid 28-feature vector.');
  }
  return features;
}
