const WRIST = 0;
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

export const MP_CATEGORY_MAP = {
  None: null,
  Closed_Fist: 'fist',
  Open_Palm: 'open_palm',
  Pointing_Up: 'point',
  Thumb_Down: null,
  Thumb_Up: 'thumbs_up',
  Victory: 'peace',
  ILoveYou: null,
};

export const ACTIONS = {
  open_palm: 'move_mouse', fist: 'left_click', point: 'context_menu',
  peace: 'scroll_mode', pinch: 'zoom_mode', thumbs_up: 'switch_panel',
  ok_sign: 'confirm', none: 'none',
};

function distance(a, b) {
  return Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
}

function angle(a, b) {
  const an = Math.hypot(...a);
  const bn = Math.hypot(...b);
  if (!an || !bn) return 0;
  return Math.acos(Math.max(-1, Math.min(1, (a[0] * b[0] + a[1] * b[1] + a[2] * b[2]) / (an * bn))));
}

function fingerUp(points, tip, pip) { return distance(points[tip], points[WRIST]) > distance(points[pip], points[WRIST]); }

export function geometryClassify(points) {
  if (!points || points.length !== 21) return { gesture: 'none', confidence: 0 };
  const palm = Math.max(distance(points[WRIST], points[MIDDLE_MCP]), 1e-4);
  const up = [
    fingerUp(points, INDEX_TIP, INDEX_PIP), fingerUp(points, MIDDLE_TIP, MIDDLE_PIP),
    fingerUp(points, RING_TIP, RING_PIP), fingerUp(points, PINKY_TIP, PINKY_PIP),
  ]; const count = up.filter(Boolean).length;
  const thumbTip = points[THUMB_TIP]; const thumbIp = points[THUMB_IP]; const thumbMcp = points[THUMB_MCP];
  const pinch = distance(thumbTip, points[INDEX_TIP]) / palm;
  const idxExt = distance(points[INDEX_TIP], points[INDEX_MCP]) / palm;
  if (!up[0] && up[1] && up[2] && up[3] && pinch < 0.20) return { gesture: 'ok_sign', confidence: 0.95 };
  if (pinch < 0.20 && !(up[1] && up[2] && up[3]) && idxExt > 0.48) return { gesture: 'pinch', confidence: 0.92 };
  if (count === 0) return { gesture: (thumbTip[1] < thumbMcp[1] - 0.04 && thumbTip[1] < thumbIp[1] && distance(thumbTip, points[WRIST]) / palm > 1.15) ? 'thumbs_up' : 'fist', confidence: count === 0 ? (thumbTip[1] < thumbMcp[1] - 0.04 && thumbTip[1] < thumbIp[1] ? 0.95 : 0.92) : 0 };
  if (count === 4) return { gesture: pinch < 0.20 ? 'ok_sign' : 'open_palm', confidence: 0.95 };
  if (up[0] && up[1] && !up[2] && !up[3]) return { gesture: 'peace', confidence: 0.95 };
  if (up[0] && !up[1] && !up[2] && !up[3]) {
    if (pinch < 0.20) return { gesture: 'pinch', confidence: 0.95 };
    if (pinch >= 0.25) return { gesture: 'point', confidence: 0.95 };
  }
  if (pinch < 0.18 && !(up[1] && up[2] && up[3])) return { gesture: 'pinch', confidence: 0.92 };
  return { gesture: 'none', confidence: 0 };
}

export class HybridRecognizer {
  constructor({ threshold = 0.72, smoothingFrames = 5, holdFrames = 4 } = {}) {
    this.threshold = threshold; this.history = []; this.smoothingFrames = smoothingFrames;
    this.holdFrames = holdFrames; this.pending = 'none'; this.pendingCount = 0; this.confirmed = 'none';
  }
  reset() { this.history = []; this.pending = 'none'; this.pendingCount = 0; this.confirmed = 'none'; }
  classify(points, mpCategory, mpConfidence, svm) {
    if (!points || points.length < 21) return this.#hold('none', 0);
    const geometry = geometryClassify(points);
    let raw = ['pinch', 'ok_sign'].includes(geometry.gesture) ? geometry : { gesture: 'none', confidence: 0 };
    if (raw.gesture === 'none') {
      const mapped = MP_CATEGORY_MAP[mpCategory];
      raw = mapped && mpConfidence >= 0.60 ? { gesture: mapped, confidence: mpConfidence } : geometry;
    }
    if (raw.gesture === 'none' && svm && svm.confidence >= this.threshold && svm.gesture !== 'none') raw = svm;
    return this.#hold(raw.gesture, raw.confidence);
  }
  #hold(raw, confidence) {
    this.history.push(raw); if (this.history.length > this.smoothingFrames) this.history.shift();
    const counts = this.history.reduce((m, item) => m.set(item, (m.get(item) || 0) + 1), new Map());
    const smooth = [...counts.entries()].sort((a, b) => b[1] - a[1])[0][0];
    if (smooth === this.pending) this.pendingCount += 1; else { this.pending = smooth; this.pendingCount = 1; }
    if (this.pendingCount >= this.holdFrames) this.confirmed = smooth;
    return { gesture: this.confirmed, confidence: this.confirmed === smooth ? confidence : 0, rawGesture: raw, smoothedGesture: smooth, pendingCount: this.pendingCount };
  }
}

export class ActionController {
  constructor({ onCursor, onClick, onContext, onScroll, onZoom, onPanel, onConfirm, onDrag } = {}) {
    this.enabled = false; this.emergencyStopped = false; this.lastFrame = -1; this.clickArmed = false;
    this.mode = 'normal'; this.dragging = false; this.lastClick = 0; this.lastPanel = -Infinity; this.lastConfirm = -Infinity; this.prevCursor = null; this.smoothedCursor = null; this.zoomAnchor = null; this.zoomYAnchor = null;
    this.closingLatched = false; this.releaseStreak = 0;
    this.onCursor = onCursor || (() => {}); this.onClick = onClick || (() => {}); this.onContext = onContext || (() => {});
    this.onScroll = onScroll || (() => {}); this.onZoom = onZoom || (() => {}); this.onPanel = onPanel || (() => {});
    this.onConfirm = onConfirm || (() => {}); this.onDrag = onDrag || (() => {});
  }
  setEnabled(value) { this.enabled = Boolean(value) && !this.emergencyStopped; if (!this.enabled) this.reset(); }
  emergencyStopNow() { this.emergencyStopped = true; this.enabled = false; this.reset(); }
  rearm() { this.emergencyStopped = false; this.reset(); }
  #releaseDrag() { if (this.dragging) this.onDrag(null, false); this.dragging = false; }
  reset() { this.#releaseDrag(); this.mode = 'normal'; this.clickArmed = false; this.prevCursor = null; this.smoothedCursor = null; this.zoomAnchor = null; this.zoomYAnchor = null; this.closingLatched = false; this.releaseStreak = 0; }
  #closingIntent(points) {
    if (!points || points.length !== 21) { this.closingLatched = false; this.releaseStreak = 0; return false; }
    const triplets = [[INDEX_MCP, INDEX_PIP, INDEX_TIP], [MIDDLE_MCP, MIDDLE_PIP, MIDDLE_TIP], [RING_MCP, RING_PIP, RING_TIP], [PINKY_MCP, PINKY_PIP, PINKY_TIP]];
    const angles = triplets.map(([m, p, t]) => angle(points[p].map((v, i) => points[p][i] - points[m][i]), points[t].map((v, i) => points[t][i] - points[p][i])));
    const curled = angles.filter((v) => v >= 0.65).length;
    if (angles[0] >= 0.65 && curled >= 2) { this.closingLatched = true; this.releaseStreak = 0; return true; }
    if (this.closingLatched && angles[0] < 0.55 && angles.filter((v) => v >= 0.55).length <= 1) this.releaseStreak += 1; else if (this.closingLatched) this.releaseStreak = 0;
    if (this.releaseStreak >= 2) { this.closingLatched = false; this.releaseStreak = 0; }
    return this.closingLatched;
  }
  update(result, points, frameId, now = performance.now()) {
    if (frameId === this.lastFrame) return { dispatched: false, reason: 'stale_frame' }; this.lastFrame = frameId;
    if (!points || result.gesture === 'none') { this.reset(); return { dispatched: false, reason: 'hand_loss' }; }
    if (!this.enabled) return { dispatched: false, reason: 'disabled' };
    const gesture = result.gesture;
    if (gesture !== 'fist') this.#releaseDrag();
    if (gesture !== 'peace') this.prevCursor = null;
    if (gesture !== 'pinch') { this.zoomAnchor = null; this.zoomYAnchor = null; }
    if (gesture === 'open_palm') {
      const closing = this.#closingIntent(points);
      const transition = result.rawGesture && result.rawGesture !== 'open_palm';
      if (closing || transition) {
        return { dispatched: false, reason: closing ? 'closing_intent' : 'transition_gating' };
      }
      this.clickArmed = true;
      this.mode = 'normal';
      this.onCursor(this.#smoothCursor(this.#cursor(points[MIDDLE_MCP])));
      return { dispatched: true, action: 'move_mouse' };
    }
    const stable = Number.isFinite(result.confidence) && result.confidence > 0 && (!result.rawGesture || result.rawGesture === gesture);
    if (gesture === 'fist') {
      if (!stable) return { dispatched: false, reason: 'unstable_transition' };
      if (this.clickArmed && now - this.lastClick >= 500) { this.onClick(); this.lastClick = now; this.clickArmed = false; }
      this.dragging = true; this.mode = 'drag';
      this.onDrag(this.#cursor(points[MIDDLE_MCP]), true);
      return { dispatched: true, action: 'left_click_or_drag' };
    }
    if (gesture === 'point') {
      if (!stable) return { dispatched: false, reason: 'unstable_transition' };
      this.mode = 'normal';
      if (this.clickArmed && now - this.lastClick >= 500) { this.onContext(this.#cursor(points[MIDDLE_MCP])); this.lastClick = now; this.clickArmed = false; }
      return { dispatched: true, action: 'context_menu' };
    }
    if (gesture === 'peace') {
      this.mode = 'scroll';
      const y = points[WRIST][1];
      if (this.prevCursor == null) {
        this.prevCursor = { y };
      } else {
        const delta = y - this.prevCursor.y;
        if (Math.abs(delta) > 0.015) {
          this.onScroll(delta);
          this.prevCursor = { y };
        }
      }
      return { dispatched: true, action: 'scroll_mode' };
    }
    if (gesture === 'pinch') {
      this.mode = 'zoom';
      const d = distance(points[THUMB_TIP], points[INDEX_TIP]);
      const py = points[MIDDLE_MCP][1];
      if (this.zoomAnchor == null) {
        this.zoomAnchor = d;
        this.zoomYAnchor = py;
        return { dispatched: true, action: 'zoom_mode' };
      }
      const dd = d - this.zoomAnchor;
      const dy = this.zoomYAnchor == null ? 0 : this.zoomYAnchor - py;
      if (Math.abs(dd) > 0.02) {
        this.onZoom(dd);
        this.zoomAnchor = d;
        this.zoomYAnchor = py;
      } else if (Math.abs(dy) > 0.025) {
        this.onZoom(dy);
        this.zoomAnchor = d;
        this.zoomYAnchor = py;
      }
      return { dispatched: true, action: 'zoom_mode' };
    }
    if (gesture === 'thumbs_up') {
      if (!stable) return { dispatched: false, reason: 'unstable_transition' };
      this.mode = 'normal';
      if (now - this.lastPanel >= 1000) { this.onPanel(); this.lastPanel = now; return { dispatched: true, action: 'switch_panel' }; }
      return { dispatched: false, reason: 'cooldown' };
    }
    if (gesture === 'ok_sign') {
      if (!stable) return { dispatched: false, reason: 'unstable_transition' };
      this.mode = 'normal';
      if (now - this.lastConfirm >= 600) { this.onConfirm(); this.lastConfirm = now; return { dispatched: true, action: 'confirm' }; }
      return { dispatched: false, reason: 'cooldown' };
    }
    return { dispatched: false, reason: 'unmapped' };
  }
  #cursor(tip) { const clamp = (v) => Math.max(0, Math.min(1, (v - 0.20) / 0.60)); return { x: clamp(tip[0]), y: clamp(tip[1]) }; }
  #smoothCursor(point) { if (!this.smoothedCursor) this.smoothedCursor = point; const distanceMoved = Math.hypot(point.x - this.smoothedCursor.x, point.y - this.smoothedCursor.y); const speed = Math.min(1, distanceMoved / 0.06); let alpha = 0.25 + 0.60 * speed; alpha *= 1 + (0.35 - 0.35) * 0.5; this.smoothedCursor = { x: this.smoothedCursor.x + alpha * (point.x - this.smoothedCursor.x), y: this.smoothedCursor.y + alpha * (point.y - this.smoothedCursor.y) }; return this.smoothedCursor; }
}
