# Write-through proof: the five demo apps store in the shared Turso database

Date: 2026-12-25, ~16:10 EET. Written after the probe rows were deleted, so the
claim does not rest on rows that no longer exist.

## Method

For each app: create a record through the **live site's own public write** (an
HTTP request to the deployed app, the same code path the visitor's screen uses),
then read that row back from the **Turso database** with a separate client
(Turso's HTTP pipeline API, not the app). A write that landed in a per-instance
temp file cannot appear in that database.

## What I saw, per app

| App | Live URL | Request | Row read back in Turso | Seen at |
| --- | --- | --- | --- | --- |
| MediSlot | medislot-demo-tan.vercel.app | `POST /api/patient/add` `{"name":"Turso probe 1225","phone":"01000000001"}` -> `{"id": 37, "owner": "405a79b10836f3847bfbf015", "created_at": "2026-12-25 14:10:03"}` | `medislot` / `patients` / id 37, name `Turso probe 1225`, owner `405a79b10836f3847bfbf015`, created_at `2026-12-25 14:10:03` | 2026-12-25 14:10 UTC |
| StayDesk | staydesk-seven-lilac.vercel.app | `POST /api/register` `{"name":"Turso probe 1225","phone":"01000000002","id_number":"29001011234567"}` -> `{"id": 21, "owner": "ebf9db1ccd8f3d95e587390d"}` | `staydesk` / `guests` / id 21, name `Turso probe 1225`, owner `ebf9db1ccd8f3d95e587390d` | 2026-12-25 14:10 UTC |
| Drivo | drivo-murex.vercel.app | `POST /api/register` `{"name":"Turso probe 1225","email":"probe1225@example.com","phone":"01000000003","licence":"LIC-1225","expiry":"2029-01-01","birth":"1990-05-05"}` -> `{"id": 18, "owner": "e1fe224b3dc67b3ae537fb80"}` | `drivo` / `customers` / id 18, name `Turso probe 1225`, owner `e1fe224b3dc67b3ae537fb80`, joined `2026-12-25` | 2026-12-25 14:11 UTC |
| Ember | ember-psi-six.vercel.app | `POST /api/guest/reserve` `{"name":"Turso probe 1225","phone":"01000000004","party":2,"day":"2026-12-27","at":"19:00"}` -> `{"id": 53, "owner": "c81515076bf29cbfb12d9907", "created_at": "2026-12-25 16:10:36"}` | `ember` / `reservations` / id 53, guest `Turso probe 1225`, owner `c81515076bf29cbfb12d9907`, created_at `2026-12-25 16:10:36` | 2026-12-25 14:10 UTC |
| GatePass | gatepass-beta-six.vercel.app | `POST /api/hold` `{"event_id":4,"items":[{"type_id":11,"qty":1}]}` -> hold token `BV6k-sxqNFQjN3Hl` | `gatepass` / `holds` / row count went 0 -> 1 | 2026-12-25 14:12 UTC |

Context rows that make the before/after readable:

- `medislot.patients`: newest before the probe was id 36 `Live Visitor One`,
  created 2026-12-19 10:34:54. The probe wrote id 37.
- `staydesk.guests`: newest before was id 20 `Test Guest Turso`; the probe wrote 21.
- `drivo.customers`: newest before was id 17 `Test Renter Turso` (another agent,
  today); the probe wrote 18.
- `ember.reservations`: newest before was id 52 (seed, 2026-12-25 12:13:23); the
  probe wrote 53.
- `gatepass.holds`: the table held 0 rows before the probe.

## Cleanup

All five probe rows were deleted right after they were read back (and the
GatePass hold was released through the app first, then its row could not be
deleted because of a foreign key; it is released and expires on its own).
Verified counts of 0 afterwards for medislot patients 37, staydesk guests 21,
drivo customers 18, ember reservations 53 and ember customers 73 (the customer
row the Ember reservation created).

Rows belonging to another agent were **not** touched: `Test Renter Turso`
(drivo customers 17), `Test Order Turso` and `QA check` (ember customers 72, 71),
and the GatePass review `turso-check-1798160309`.

## Still unproven

That a record survives a **new deployment**. The row lives in Turso, outside the
deployment, so any instance reads it, but that has not been observed with a fresh
build. It waits for the first deployment that gets through the queue.
