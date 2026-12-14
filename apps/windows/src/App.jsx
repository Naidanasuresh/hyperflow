import React, { useEffect, useState } from "react";
import { OUTPUT_SCRIPTS, SUPPORTED_LANGUAGES } from "@hyperflow/shared-contracts";
import { createApiClient } from "./services/apiClient.js";

const defaultClient = createApiClient();

export default function App({ apiClient = defaultClient }) {
  const [sourceLang, setSourceLang] = useState("te-IN");
  const [targetLang, setTargetLang] = useState("te-IN");
  const [outputScript, setOutputScript] = useState("native");
  const [apiStatus, setApiStatus] = useState("checking");
  const [apiError, setApiError] = useState(null);

  useEffect(() => {
    const controller = new AbortController();
    apiClient
      .health(controller.signal)
      .then((res) => {
        setApiStatus(res?.status === "ok" ? "connected" : "degraded");
        setApiError(null);
      })
      .catch((err) => {
        if (err?.name === "AbortError") return;
        setApiStatus("offline");
        setApiError(err?.message || "Unable to reach Dwani API");
      });
    return () => controller.abort();
  }, [apiClient]);

  return (
    <main style={{ maxWidth: 720, margin: "0 auto", padding: "var(--hf-space-lg)" }}>
      <header style={{ marginBottom: "var(--hf-space-lg)" }}>
        <h1 style={{ margin: 0 }}>Dwani by Hyperflow</h1>
        <p style={{ color: "var(--hf-muted)", marginTop: 4 }}>
          LOW COST. NO COST. — Cloud-powered multilingual voice productivity (Sarvam AI)
        </p>
        <p data-testid="api-status">
          Backend status: <strong>{apiStatus}</strong>
        </p>
        {apiError && (
          <p role="alert" style={{ color: "var(--hf-error)" }}>
            {apiError}
          </p>
        )}
      </header>

      <section
        style={{
          background: "var(--hf-surface)",
          border: "1px solid var(--hf-border)",
          borderRadius: "var(--hf-radius)",
          padding: "var(--hf-space-md)",
          display: "grid",
          gap: "var(--hf-space-md)",
        }}
      >
        <label>
          Source Language{" "}
          <select
            aria-label="Source Language"
            value={sourceLang}
            onChange={(e) => setSourceLang(e.target.value)}
          >
            {SUPPORTED_LANGUAGES.map((lang) => (
              <option key={lang.code} value={lang.code}>
                {lang.name} ({lang.code})
              </option>
            ))}
          </select>
        </label>

        <label>
          Target Language{" "}
          <select
            aria-label="Target Language"
            value={targetLang}
            onChange={(e) => setTargetLang(e.target.value)}
          >
            {SUPPORTED_LANGUAGES.map((lang) => (
              <option key={lang.code} value={lang.code}>
                {lang.name} ({lang.code})
              </option>
            ))}
          </select>
        </label>

        <label>
          Output Script{" "}
          <select
            aria-label="Output Script"
            value={outputScript}
            onChange={(e) => setOutputScript(e.target.value)}
          >
            {OUTPUT_SCRIPTS.map((script) => (
              <option key={script} value={script}>
                {script}
              </option>
            ))}
          </select>
        </label>
      </section>
    </main>
  );
}
