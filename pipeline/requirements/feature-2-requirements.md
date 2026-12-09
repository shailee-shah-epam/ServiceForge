| Field | Value |
|---|---|
| **Feature** | 2 — Parts Stock and Job Reservations |
| **Phase** | 1 — Requirements |
| **Agent** | ba-agent |
| **Inputs read** | `pipeline/features/feature-1-technician-availability.md`, `pipeline/decisions/feature-1-decisions.md`, `pipeline/features/feature-2-parts-stock.md`, all existing feature and requirements directories, all `.github/rules/*.md` |
| **Date** | 2026-12-09 |

# Requirements — Feature 2: Parts Stock and Job Reservations

| Field | Value |
|---|---|
| **Derived from** | `pipeline/features/feature-2-parts-stock.md` |
| **Precedence** | If anything here conflicts with the spec, the spec wins |

## User stories
1. **As a dispatcher**, I want to check a part's available quantity, so I can confirm stock before scheduling material for a job.
2. **As a dispatcher**, I want to reserve one or more parts for an existing booked job, so the scheduled job is assured the required stock without partial allocation.
3. **As a dispatcher**, I want to list the parts reserved for a booked job, so I can review its required material.

## Acceptance criteria
| # | Given | When | Then |
|---|---|---|---|
| AC1 | Mock data has been seeded at application startup | A caller requests `GET /api/parts/{partId}` for an existing part | The response is `200` and includes the part `id`, `name`, `sku`, and `quantityAvailable` |
| AC2 | A part id is unknown | A caller requests `GET /api/parts/{partId}` | The response is `404` with an `ApiError` body and stock is unchanged |
| AC3 | An existing booked job and sufficient stock exist for every requested part | A caller sends `POST /api/jobs/{jobId}/parts/reservations` with `{ "reservations": [{ "partId": 1, "quantity": 2 }] }` | The response is success, every requested part quantity is decremented from `quantityAvailable`, and the job's reservation list includes the reserved part and quantity |
| AC4 | A reservation request includes multiple parts and at least one part has insufficient stock | A caller submits the request | The response is `400` with an `ApiError`, no requested stock is decremented, and no reservation is added |
| AC5 | A reservation references an unknown job or unknown part | A caller submits the request | An unknown job returns `404`; an unknown part returns `404`; no stock is decremented and no reservation is added |
| AC6 | A reservation quantity is zero, negative, or missing; or the reservation list is empty | A caller submits the request | The response is `400` with an `ApiError`, no stock is decremented, and no reservation is added |
| AC7 | One or more reservations were successfully added to an existing booked job | A caller requests `GET /api/jobs/{jobId}/parts/reservations` | The response is `200` and lists the reserved parts with part id, name, SKU, and reserved quantity |
| AC8 | A job is unknown or has no successful reservations | A caller requests `GET /api/jobs/{jobId}/parts/reservations` | An unknown job returns `404` with an `ApiError`; a known job with no reservations returns `200` with an empty list |
| AC9 | An identical successful reservation request is submitted again for the same job and parts | A caller repeats the `POST /api/jobs/{jobId}/parts/reservations` request | The response remains successful, stock is not decremented again, and no duplicate reservation line is added |

## Edge cases
- **Insufficient or partial stock** — A request succeeds only when every line can be fulfilled; one insufficient line causes `400` and no stock decrement or reservation writes.
- **Unknown job** — `POST` and `GET` for a job id absent from the Feature 1 mock store return `404` with `ApiError.message`.
- **Unknown part** — An unknown part in a reservation or stock lookup returns `404` with `ApiError`; the lookup leaves stock unchanged.
- **Invalid quantity** — Zero, negative, null, or non-numeric quantities are rejected with `400` and `ApiError`.
- **Empty request** — A missing or empty `reservations` collection returns `400` and performs no writes.
- **Duplicate part entries** — Assumption: duplicate `partId` entries are rejected with `400` unless HG-1 clarifies and approves combining quantities. This assumption prevents an ambiguous double-decrement.
- **Repeated POST** — Assumption: repeated identical reservation requests are idempotent: no additional stock decrement and no duplicate reservation line are created when the same job and part reservation payload is submitted again. Repeated input requires a stable request identity or an established in-memory key derived from job id plus part id and quantity.
- **Concurrent requests** — Reservation validation and decrement must be atomic so concurrent requests cannot oversubscribe the same in-memory stock. The implementation must use one synchronized/atomic mock-store operation, not separate read/check/write calls.
- **Exact-stock boundary** — A request for quantity exactly equal to `quantityAvailable` succeeds and leaves stock at zero.
- **Synthetic data only** — Seeded names and SKUs must contain no PII or secrets.

## Dependencies
- **Feature 1 booked-job contract** — Reuse `POST /api/jobs`, `Job`, and `MockDataStore` findings that an existing booked job is the only valid reservation target. No duplicate scheduling logic is introduced.
- **Feature 1 45-minute travel-buffer decision** — Reuse the job's scheduled context only if the implementation needs to reason about job timing; it is not used to calculate stock availability or reservation conflicts in this feature.
- **Mock/in-memory convention** — Parts and reservations are seeded or retained in `MockDataStore` and reset on application restart; no database or external inventory service is introduced.
- **REST error convention** — Validation errors use `400` and not-found errors use `404`, each with an `ApiError` body.
- **Not a dependency** — Low-stock alerts, cancellation/reschedule handling, catalog CRUD, warehouse/van routing, billing, and partial reservation handling are explicitly outside scope and must not affect this implementation.

## Metrics
- **Stock balance** — `quantityAvailable` observed before and after reservation through `GET /api/parts/{partId}`.
- **Atomic failure** — Stock and reservations are unchanged after one failed request containing multiple parts.
- **Reservation visibility** — A successful job reservation appears exactly once per successful part line through `GET /api/jobs/{jobId}/parts/reservations`.
- **HTTP behavior** — Each acceptance criterion is observable by response status and `ApiError.message` or success body.

## Handoff
**Verdict:** READY
**Open questions for a human:** Confirm the assumed `POST /api/jobs/{jobId}/parts/reservations` route, reservation request shape, and duplicate-part behavior. Repeated POST requests are confirmed idempotent: identical successful submissions must not decrement stock or add duplicate reservation lines again.
**Blocking findings:** None
