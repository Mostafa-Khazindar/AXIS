export function createConsentState() {
  return { cameraAcknowledged: false, researchConsent: false, submissionConsent: false };
}

export function acknowledgeCamera(state) {
  return { ...state, cameraAcknowledged: true };
}

export function resetConsentState() {
  return createConsentState();
}
