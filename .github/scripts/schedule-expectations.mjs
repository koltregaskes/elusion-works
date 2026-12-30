// Cadence comes from the workflow cron. GitHub often starts these jobs hours
// after the named minute, so staleAfterHours is wider than the cron interval.
export const SCHEDULED_WORKFLOWS = [
  {
    name: "Elusion Works Site Health Check",
    file: "site-health.yml",
    cron: "15 7,19 * * *",
    staleAfterHours: 24,
  },
  {
    name: "Refresh Orbit Census data",
    file: "orbit-census-data.yml",
    cron: "17 */6 * * *",
    staleAfterHours: 12,
  },
];

export function classifySchedule({ lastScheduleRun, now, staleAfterHours }) {
  if (!lastScheduleRun) {
    return { kind: "missed_schedule", reason: "no schedule run exists on main" };
  }
  const started = Date.parse(lastScheduleRun.run_started_at || lastScheduleRun.created_at);
  if (!Number.isFinite(started)) {
    return { kind: "missed_schedule", reason: "latest schedule run has no start time" };
  }
  const ageHours = (now - started) / 36e5;
  if (ageHours > staleAfterHours) {
    return {
      kind: "stale_schedule",
      reason: `latest schedule run is ${ageHours.toFixed(1)} hours old`,
      ageHours,
    };
  }
  return { kind: "fresh", ageHours };
}

export function scheduleEventId(workflowFile, lastScheduleRun, kind) {
  const runId = lastScheduleRun?.id ? String(lastScheduleRun.id) : "none";
  return `${kind}:${workflowFile}:${runId}`;
}

export function scheduleOccurredAt({ lastScheduleRun, now, staleAfterHours, kind }) {
  if (kind === "stale_schedule" && lastScheduleRun) {
    const started = Date.parse(lastScheduleRun.run_started_at || lastScheduleRun.created_at);
    if (Number.isFinite(started)) {
      return new Date(started + staleAfterHours * 36e5).toISOString();
    }
  }
  return new Date(now).toISOString();
}
