| Field | Value |
|---|---|
| **Feature** | 2 — Parts Stock and Job Reservations |
| **Phase** | 1 — Requirements |
| **Agent** | ba-agent |
| **Inputs read** | `pipeline/features/feature-2-parts-stock-reservation.md`; Jira EPMINAI-6308; `pipeline/features/`; `pipeline/requirements/`; `pipeline/decisions/`; all `.github/rules/*.md` |
| **Date** | 2026-12-10 |

# Requirements — Feature 2: Parts Stock and Job Reservations

| Field | Value |
|---|---|
| **Derived from** | `pipeline/features/feature-2-parts-stock-reservation.md` |
| **Precedence** | If anything here conflicts with the spec, the spec wins |

## User stories
1. **As a dispatcher**, I want to check a part's available quantity, so I can confirm stock before assigning material to a job.
2. **As a dispatcher**, I want to reserve one or more parts for an existing booked job, so every required part is allocated atomically.
3. **As a dispatcher**, I want to list the parts reserved for a booked job, so I can review its material requirements.

## Acceptance criteria
| # | Given | When | Then |
|---|---|---|---|
| AC1 | Mock data has seeded an existing part | A caller sends `GET /api/parts/{partId}` | The response is `200` with `id`, `name`, `sku`, and `quantityAvailable` |
| AC2 | The requested part id does not exist | A caller sends `GET /api/parts/{partId}` | The response is `404` with an `ApiError` body and stock is unchanged |
| AC3 | An existing booked job and sufficient stock exist for all reservation lines | A caller sends `POST /api/jobs/{jobId}/parts/reservations` with `{ "reservations": [{ "partId": 1, "quantity": 2 }] }` | The response succeeds, each requested quantity is decremented once, and the reservation appears in the job reservation list |
| AC4 | A multi-part request has at least one insufficient line | A caller submits the request | The response is `400` with an `ApiError`, no stock is decremented, and no reservation is added |
| AC5 | The job or a requested part is unknown | A caller submits the reservation | Unknown job or unknown part returns `404` with `ApiError`; no stock or reservation changes occur |
| AC6 | A reservation quantity is missing, zero, negative, or the reservation list is empty | A caller submits the request | The response is `400` with `ApiError`; no stock or reservation changes occur |
| AC7 | Successful reservations exist for a job | A caller sends `GET /api/jobs/{jobId}/parts/reservations` | The response is `200` and lists each reserved part id, name, SKU, and quantity |
| AC8 | A requested job is unknown or has no successful reservations | A caller requests that job's reservation list | An unknown job returns `404` with `ApiError`; a known job with no reservations returns `200` with an empty list |
| AC9 | An identical successful reservation is submitted again | A caller repeats the exact `POST /api/jobs/{jobId}/parts/reservations` payload | The response succeeds, stock is not decremented again, and no duplicate reservation line is added |
| AC10 | The Angular application is available | A dispatcher opens the parts reservation screen and queries a known part | The UI displays the part's name, SKU, and available quantity |
| AC11 | The Angular application has a valid existing job and sufficient stock | A dispatcher submits a one-or-more-part reservation | The UI shows success and refreshed available stock and job reservation details |
| AC12 | The backend rejects a reservation | A dispatcher submits an invalid, unknown, insufficient, or empty reservation | The UI shows a clear non-PII error message and retains unchanged stock/reservation state |

## Edge cases
- **Atomic multi-part reservation** — Any insufficient or invalid line rejects the entire request before stock or reservation writes.
- **Unknown job** — `POST` and `GET` reservations for an absent job id return `404` with `ApiError`.
- **Unknown part** — Unknown part stock lookup or reservation line returns `404` with `ApiError`.
- **Invalid quantity** — Zero, negative, null, and missing quantities return `400` with `ApiError`.
- **Empty request** — A missing or empty `reservations` collection returns `400`.
- **Duplicate part entries** — Duplicate `partId` entries are assumed invalid and return `400`; combining quantities requires human-approved scope clarification.
- **Repeated identical POST** — Identical repeated successful requests are idempotent and do not decrement stock or add duplicate lines again.
- **Concurrent requests** — Validation and stock decrement must be one synchronized or atomic mock-store operation so concurrent requests cannot oversubscribe stock.
- **Exact-stock boundary** — Reservation quantity equal to `quantityAvailable` succeeds and leaves stock at zero.
- **Synthetic data only** — Seed names, SKUs, job ids, and UI fixtures contain no PII or secrets.

## Dependencies
- **Feature 1 booked-job contract** — Reuse `POST /api/jobs`, `Job`, and `MockDataStore`; an existing booked job is required for reservation.
- **Feature 1 travel-buffer decision** — Use no overlap or availability logic in this feature; existing 45-minute scheduling context remains outside stock allocation.
- **Mock/in-memory convention** — Parts and reservations live in `MockDataStore` and reset on restart; no database or external service is introduced.
- **REST error convention** — Validation errors use `400` and unknown resources use `404`, both with `ApiError`.
- **Not a dependency** — Alerts, cancellation/restocking, catalog CRUD, warehouses, vans, billing, and partial reservations are excluded.

## Metrics
- **Stock balance** — Compare `quantityAvailable` before and after reservation through `GET /api/parts/{partId}`.
- **Atomic failure** — Failed multi-part requests leave stock and job reservations unchanged.
- **Reservation visibility** — A successful reservation appears through `GET /api/jobs/{jobId}/parts/reservations` exactly once per successful line.
- **HTTP behavior** — Each API acceptance criterion is pass/fail by status, `ApiError`, and response body.
- **Frontend behavior** — Stock lookup, success submission, refreshed reservation list, and error display are observable in Angular tests.

## Handoff
**Verdict:** READY
**Open questions for a human:** Confirm route, payload, duplicate-part behavior, Angular UI scope, and idempotency assumptions. The requirements retain explicit assumptions for the ticket and do not silently add out-of-scope behavior.
**Blocking findings:** None
