import fs from "node:fs";
import { insertAlertEvent, redact } from "./insert-alert-event.mjs";
import {
  SCHEDULED_WORKFLOWS,
  classifySchedule,
  scheduleEventId,
  scheduleOccurredAt,
} from "./schedule-expectations.mjs";

function writeSummary(title, lines) {
  const text = [`# ${title}`, "", ...lines, ""].join("\n");
  const summaryPath = process.env.GITHUB_STEP_SUMMARY;
  if (summaryPath) fs.appendFileSync(summaryPath, text);
  console.log(text);
}

async function latestScheduleRun({ repository, token, workflowFile }) {
  const url = new URL(
    `https://api.github.com/repos/${repository}/actions/workflows/${workflowFile}/runs`,
  );
  url.searchParams.set("event", "schedule");
  url.searchParams.set("branch", "main");
  url.searchParams.set("per_page", "1");
  const response = await fetch(url, {
    headers: {
      Accept: "application/vnd.github+json",
      Authorization: `Bearer ${token}`,
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "elusion-works-schedule-watch",
    },
  });
  if (response.status === 404) return null;
  if (!response.ok) {
    throw new Error(`GitHub Actions listing failed with HTTP ${response.status}`);
  }
  const body = await response.json();
  return body.workflow_runs?.[0] || null;
}

if (!process.env.ROOMS_OS_DATABASE_URL) {
  writeSummary("NOT DELIVERED: missed or stale schedule alert", [
    "Reason: ROOMS_OS_DATABASE_URL is not set on this repository.",
    "Route: public.rooms_os_alert_events.",
    "This workflow does not open a GitHub Issue. Issues stay disabled.",
  ]);
  process.exit(1);
}

const repository = process.env.GITHUB_REPOSITORY || process.env.ALERT_REPOSITORY;
const token = process.env.GITHUB_TOKEN || "";
if (!repository || !token) {
  writeSummary("NOT DELIVERED: missed or stale schedule alert", [
    "Reason: GITHUB_REPOSITORY or GITHUB_TOKEN is missing.",
  ]);
  process.exit(1);
}

const now = Date.now();
const findings = [];
const delivered = [];

try {
  for (const workflow of SCHEDULED_WORKFLOWS) {
    const lastScheduleRun = await latestScheduleRun({
      repository,
      token,
      workflowFile: workflow.file,
    });
    const classification = classifySchedule({
      lastScheduleRun,
      now,
      staleAfterHours: workflow.staleAfterHours,
    });
    if (classification.kind === "fresh") {
      findings.push(
        `- ${workflow.name}: fresh. Last schedule run ${lastScheduleRun.id} started ${lastScheduleRun.run_started_at || lastScheduleRun.created_at}.`,
      );
      continue;
    }

    const sourceEventId = scheduleEventId(workflow.file, lastScheduleRun, classification.kind);
    const htmlUrl = lastScheduleRun?.html_url
      || `https://github.com/${repository}/actions/workflows/${workflow.file}`;
    const occurredAt = scheduleOccurredAt({
      lastScheduleRun,
      now,
      staleAfterHours: workflow.staleAfterHours,
      kind: classification.kind,
    });
    const title = classification.kind === "missed_schedule"
      ? `${workflow.name} schedule missed`
      : `${workflow.name} schedule stale`;
    const summary = [
      `${workflow.name} ${classification.kind.replace("_", " ")} in ${repository}.`,
      `Cron ${workflow.cron}. ${classification.reason}.`,
      htmlUrl,
    ].join(" ");

    const result = await insertAlertEvent({
      repository,
      sourceEventId,
      eventKind: classification.kind,
      title,
      summary,
      sourceRefType: lastScheduleRun ? "github_actions_run" : "github_actions_workflow",
      sourceUrl: htmlUrl,
      occurredAt,
      metadata: {
        repository,
        workflow: workflow.name,
        workflowPath: `.github/workflows/${workflow.file}`,
        cron: workflow.cron,
        staleAfterHours: workflow.staleAfterHours,
        lastScheduleRunId: lastScheduleRun?.id || null,
        lastScheduleRunStartedAt: lastScheduleRun?.run_started_at || lastScheduleRun?.created_at || null,
        reason: classification.reason,
        linearIssue: "KOL-6328",
        route: "rooms_os_alert_events",
        producer: "schedule-watch",
        issuesEnabled: false,
      },
    });
    delivered.push(
      `- ${workflow.name}: ${classification.kind}. Alert id ${result.alertId}.${result.deduped ? " Deduped." : ""}`,
    );
  }

  writeSummary(
    delivered.length ? "DELIVERED: missed or stale schedule alert" : "Schedule watch: all watched schedules are fresh",
    [
      ...findings,
      ...delivered,
      "",
      "Route: public.rooms_os_alert_events. Reader: public.rooms_os_alert_feed_v.",
      "This workflow does not open a GitHub Issue. Issues stay disabled.",
    ],
  );
} catch (error) {
  writeSummary("NOT DELIVERED: missed or stale schedule alert", [
    `Reason: ${redact(error)}`,
    ...findings,
    ...delivered,
  ]);
  process.exit(1);
}
