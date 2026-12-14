export const SUPPORTED_LANGUAGES = Object.freeze([
  { code: "te-IN", name: "Telugu", nativeScript: "Telu", romanLabel: "Tenglish" },
  { code: "hi-IN", name: "Hindi", nativeScript: "Deva", romanLabel: "Hinglish" },
  { code: "ta-IN", name: "Tamil", nativeScript: "Taml", romanLabel: "Tanglish" },
  { code: "kn-IN", name: "Kannada", nativeScript: "Knda", romanLabel: "Kanglish" },
  { code: "ml-IN", name: "Malayalam", nativeScript: "Mlym", romanLabel: "Malayamish" },
  { code: "en-IN", name: "English", nativeScript: "Latn", romanLabel: "English" },
]);

export const SUPPORTED_LANGUAGE_CODES = Object.freeze(
  SUPPORTED_LANGUAGES.map((lang) => lang.code)
);

export const OUTPUT_SCRIPTS = Object.freeze(["native", "roman"]);

export const PROCESSING_STATUSES = Object.freeze([
  "queued",
  "recording",
  "uploading",
  "processing",
  "completed",
  "failed",
  "cancelled",
]);

export const API_ROUTES = Object.freeze({
  health: "/health",
  ready: "/ready",
  authSession: "/v1/auth/session",
  languages: "/v1/languages",
  settings: "/v1/settings",
  usage: "/v1/usage",
  transcriptions: "/v1/transcriptions",
  translations: "/v1/translations",
  transliterations: "/v1/transliterations",
});
