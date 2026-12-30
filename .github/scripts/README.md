# Workflow alert recorder

Failed watched workflows and missed or stale schedules insert one row into
`public.rooms_os_alert_events`. Rooms OS NOW reads that table through
`public.rooms_os_alert_feed_v`.

The recorder requires TLS with certificate verification using the Node platform
trust store. Connection URL `ssl`, `sslmode`, `sslcert`, `sslkey`, `sslrootcert`
and `uselibpqcompat` options are removed before passing the URL to pg, so URL
parsing cannot replace this policy or load certificate/key files. Other URL
options are preserved. A URL requesting plaintext or unverified TLS is upgraded
to verified TLS; a server without a trusted certificate fails delivery.

The database URL is read only from the repository secret name
`ROOMS_OS_DATABASE_URL`. If that secret is absent, delivery fails closed.

GitHub Issues stay disabled. These workflows do not open or comment on an Issue.

Run the offline regression with:

```sh
node --test .github/scripts/record-workflow-alert.test.mjs
node --test .github/scripts/check-missed-schedules.test.mjs
node --check .github/scripts/record-workflow-alert.mjs
node --check .github/scripts/check-missed-schedules.mjs
```

The regression reads source and injects synthetic process, filesystem and pg
objects into a VM. It never reads real environment or credential files or loads
pg. It does not prove a real TLS handshake, ledger delivery or NOW reader
visibility. Those remain owner-controlled acceptance dependencies after merge.
