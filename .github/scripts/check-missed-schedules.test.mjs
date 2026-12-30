import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { test } from "node:test";
import {
  SCHEDULED_WORKFLOWS,
  classifySchedule,
  scheduleEventId,
  scheduleOccurredAt,
} from "./schedule-expectations.mjs";

const checker = new URL("./check-missed-schedules.mjs", import.meta.url);

test("watched schedules include site health and orbit census", () => {
  const names = SCHEDULED_WORKFLOWS.map((workflow) => workflow.name);
  assert.deepEqual(names, [
    "Elusion Works Site Health Check",
    "Refresh Orbit Census data",
  ]);
});

test("a missing schedule run is a missed schedule", () => {
  const result = classifySchedule({
    lastScheduleRun: null,
    now: Date.parse("2026-12-30T10:00:00Z"),
    staleAfterHours: 24,
  });
  assert.equal(result.kind, "missed_schedule");
});

test("an old schedule run is stale, a recent one is fresh", () => {
  const now = Date.parse("2026-12-30T10:00:00Z");
  const stale = classifySchedule({
    lastScheduleRun: { id: 1, run_started_at: "2026-12-28T10:00:00Z" },
    now,
    staleAfterHours: 24,
  });
  const fresh = classifySchedule({
    lastScheduleRun: { id: 2, run_started_at: "2026-12-30T00:43:25Z" },
    now,
    staleAfterHours: 24,
  });
  assert.equal(stale.kind, "stale_schedule");
  assert.equal(fresh.kind, "fresh");
});

test("stale alerts are timestamped when the schedule becomes stale", () => {
  const now = Date.parse("2026-12-30T10:00:00Z");
  assert.equal(
    scheduleOccurredAt({
      lastScheduleRun: { id: 1, run_started_at: "2026-12-28T10:00:00Z" },
      now,
      staleAfterHours: 24,
      kind: "stale_schedule",
    }),
    "2026-12-29T10:00:00.000Z",
  );
  assert.equal(
    scheduleOccurredAt({
      lastScheduleRun: null,
      now,
      staleAfterHours: 24,
      kind: "missed_schedule",
    }),
    "2026-12-30T10:00:00.000Z",
  );
});

test("schedule event ids stay stable for the same last run", () => {
  assert.equal(
    scheduleEventId("site-health.yml", { id: 52648248032 }, "stale_schedule"),
    "stale_schedule:site-health.yml:52648248032",
  );
  assert.equal(
    scheduleEventId("orbit-census-data.yml", null, "missed_schedule"),
    "missed_schedule:orbit-census-data.yml:none",
  );
});

test("missing database secret fails closed", () => {
  const env = { ...process.env, GITHUB_REPOSITORY: "fixture/repo", GITHUB_TOKEN: "fixture-token" };
  delete env.ROOMS_OS_DATABASE_URL;
  const result = spawnSync(process.execPath, [checker.pathname], {
    encoding: "utf8",
    env,
  });
  assert.equal(result.status, 1);
  assert.match(result.stdout, /NOT DELIVERED/);
  assert.match(result.stdout, /ROOMS_OS_DATABASE_URL is not set/);
});

test("schedule checker never disables certificate verification", () => {
  const source = readFileSync(checker, "utf8");
  assert.doesNotMatch(source, /rejectUnauthorized:\s*false/);
});
