import { apiRequest } from "./client";

export function startGuestDemoApi() {
  return apiRequest("/api/guest/start", { method: "POST", body: {} });
}

export function getGuestStatusApi() {
  return apiRequest("/api/guest/status");
}

export function setGuestConsentApi(externalAiConsent) {
  return apiRequest("/api/guest/consent", {
    method: "POST",
    body: { external_ai_consent: Boolean(externalAiConsent) },
  });
}

export function exitGuestDemoApi() {
  return apiRequest("/api/guest/exit", { method: "POST", body: {} });
}
