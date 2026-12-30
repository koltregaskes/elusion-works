import { alertConnectionOptions } from "./alert-connection-options.mjs";

export function redact(error, secret = process.env.ROOMS_OS_DATABASE_URL || "") {
  let message = error && error.message ? error.message : String(error);
  if (secret) message = message.split(secret).join("[redacted]");
  return message.replace(/postgres(?:ql)?:\/\/\S+/gi, "[redacted]");
}

export async function insertAlertEvent(event) {
  const options = alertConnectionOptions(process.env.ROOMS_OS_DATABASE_URL);
  const pgModule = await import("pg");
  const Client = pgModule.default?.Client || pgModule.Client;
  const client = new Client(options);
  try {
    await client.connect();
    const inserted = await client.query(
      `INSERT INTO public.rooms_os_alert_events (
         source_system, source_stream, source_event_id, event_kind, severity,
         title, summary, source_ref_type, source_ref_id, source_url, occurred_at, metadata
       ) VALUES (
         'github-actions', $1, $2, $3, 'WARN',
         $4, $5, $6, $2, $7, $8::timestamptz, $9::jsonb
       )
       ON CONFLICT (source_system, source_stream, source_event_id) DO NOTHING
       RETURNING id::text AS id, ingested_at`,
      [
        event.repository,
        event.sourceEventId,
        event.eventKind,
        event.title,
        event.summary,
        event.sourceRefType,
        event.sourceUrl,
        event.occurredAt,
        JSON.stringify(event.metadata),
      ],
    );

    let alertId = inserted.rows[0]?.id || "";
    let ingestedAt = inserted.rows[0]?.ingested_at || "";
    let deduped = false;
    if (!alertId) {
      const existing = await client.query(
        `SELECT id::text AS id, ingested_at
           FROM public.rooms_os_alert_events
          WHERE source_system = 'github-actions'
            AND source_stream = $1
            AND source_event_id = $2`,
        [event.repository, event.sourceEventId],
      );
      alertId = existing.rows[0]?.id || "";
      ingestedAt = existing.rows[0]?.ingested_at || "";
      deduped = true;
    }
    if (!alertId) {
      throw new Error("the insert did not return an alert id");
    }
    return { alertId, ingestedAt, deduped };
  } finally {
    await client.end().catch(() => {});
  }
}
