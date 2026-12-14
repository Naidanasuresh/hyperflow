import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  API_ROUTES,
  OUTPUT_SCRIPTS,
  PROCESSING_STATUSES,
  SUPPORTED_LANGUAGES,
  SUPPORTED_LANGUAGE_CODES,
} from "../src/index.mjs";

test("supports exactly six primary languages", () => {
  assert.deepEqual(SUPPORTED_LANGUAGE_CODES, [
    "te-IN",
    "hi-IN",
    "ta-IN",
    "kn-IN",
    "ml-IN",
    "en-IN",
  ]);
  assert.equal(SUPPORTED_LANGUAGES.length, 6);
});

test("JSON schema matches JS contract exports", () => {
  const raw = readFileSync(
    new URL("../src/contracts.schema.json", import.meta.url),
    "utf8"
  );
  const schema = JSON.parse(raw);
  assert.equal(schema.aiProvider, "sarvam_ai_only");
  assert.deepEqual(schema.supportedLanguages, SUPPORTED_LANGUAGES);
  assert.deepEqual(schema.outputScripts, OUTPUT_SCRIPTS);
  assert.deepEqual(schema.processingStatuses, PROCESSING_STATUSES);
  assert.ok(API_ROUTES.health === "/health");
  assert.ok(API_ROUTES.ready === "/ready");
});
