import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { test } from "node:test";
import { alertConnectionOptions } from "./alert-connection-options.mjs";

const recorder = new URL("./record-workflow-alert.mjs", import.meta.url);
const insert = new URL("./insert-alert-event.mjs", import.meta.url);
const options = new URL("./alert-connection-options.mjs", import.meta.url);

test("connection URL cannot replace verified TLS or read certificate files", () => {
  for (const suffix of ["", "?sslmode=disable", "?sslmode=no-verify", "?sslmode=require",
    "?ssl=false", "?sslmode=prefer&uselibpqcompat=true", "?sslcert=x&sslkey=y&sslrootcert=z",
    "?SSLMODE=disable&sslmode=require&application_name=alert"]) {
    const parsedOptions = alertConnectionOptions(`postgres://fake:fixture@db.invalid/fixture${suffix}`);
    assert.equal(parsedOptions.ssl.rejectUnauthorized, true);
    const parsed = new URL(parsedOptions.connectionString);
    assert.ok([...parsed.searchParams.keys()].every((key) => !/^(ssl|uselibpqcompat)/i.test(key)));
    assert.equal(parsed.hostname, "db.invalid");
    if (suffix.includes("application_name")) assert.equal(parsed.searchParams.get("application_name"), "alert");
  }
});

test("source never disables certificate verification", () => {
  for (const file of [recorder, insert, options]) {
    const source = readFileSync(file, "utf8");
    assert.doesNotMatch(source, /rejectUnauthorized:\s*false/);
  }
  assert.match(readFileSync(options, "utf8"), /rejectUnauthorized:\s*true/);
  assert.match(readFileSync(insert, "utf8"), /alertConnectionOptions/);
});

test("missing database secret fails closed without printing a URL", () => {
  const env = {
    ...process.env,
    ALERT_RUN_ID: "123",
    ALERT_REPOSITORY: "fixture/repo",
    ALERT_WORKFLOW: "Launch contract",
    ALERT_HTML_URL: "https://example.invalid/runs/123",
    ALERT_OCCURRED_AT: "2026-12-30T10:00:00Z",
  };
  delete env.ROOMS_OS_DATABASE_URL;
  const result = spawnSync(process.execPath, [recorder.pathname], {
    encoding: "utf8",
    env,
  });
  assert.equal(result.status, 1);
  assert.match(result.stdout, /NOT DELIVERED/);
  assert.match(result.stdout, /ROOMS_OS_DATABASE_URL is not set/);
  assert.doesNotMatch(result.stdout + result.stderr, /postgres(?:ql)?:\/\//i);
});

test("invalid connection URL fails closed with no URL disclosure", () => {
  for (const url of ["fixture-not-a-url", "https://fake:fixture@db.invalid/db"]) {
    const result = spawnSync(process.execPath, [recorder.pathname], {
      encoding: "utf8",
      env: {
        ...process.env,
        ROOMS_OS_DATABASE_URL: url,
        ALERT_RUN_ID: "123",
        ALERT_REPOSITORY: "fixture/repo",
        ALERT_WORKFLOW: "Launch contract",
        ALERT_HTML_URL: "https://example.invalid/runs/123",
        ALERT_OCCURRED_AT: "2026-12-30T10:00:00Z",
      },
    });
    assert.equal(result.status, 1);
    assert.match(result.stdout, /NOT DELIVERED/);
    assert.ok(!result.stdout.includes(url));
    assert.ok(!result.stderr.includes(url));
  }
});
