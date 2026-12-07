# SMS Test Inbox API: design (stage 1)

Date: 2026-12-07
Status: approved 2026-12-07

## Intent

Developers need to answer "did my application send the SMS, and was it correct?"
without sending real messages. Their app calls this API as it would an SMS
service. The API validates the request, stores the message and lets the developer
inspect it.

This is stage 1 of a larger DLT-compliant SMS platform.

## Goals

- A developer can go from sign-up to a captured test message in a few minutes.
- The message can be sent and checked from any language over HTTP, including from
  automated tests.
- Mistakes are visible: a rejected message appears in the inbox with the reason.
- Real gateways can be added later without changing the send request format.

## Non-goals (later stages)

Real SMS delivery, gateway credentials, bulk sending, delivery webhooks,
organisations and roles, billing, React dashboard, reports and downloads,
imitating other providers' APIs, Celery and Redis.

## Anti-goals

- Any message reaching a real phone.
- A message passing here only because the checks are loose. "Passed" must mean
  the text matches the template.
- One account seeing another account's data.

## Constraints

- Python, FastAPI, MongoDB through PyMongo. Indexes are created at startup, so
  there are no migrations. (The owner chose MongoDB over PostgreSQL on 2026-12-07.)
- JWT for account actions, API keys for everything else.
- Runs with Docker Compose (API and database). Swagger UI at `/docs`.
- DLT IDs are checked for format only. Nothing is verified with a DLT portal, and
  the docs must say that passing here is not DLT approval.

## Approaches

| Approach | Trade-off | Decision |
|---|---|---|
| One API of our own | Quick to build and document. Apps written for another provider must change their sending code. | **Chosen** |
| Also imitate existing providers | Tests real integration code. Each provider's formats must be copied and kept current. | Later, if developers need it |
| Own API plus real gateway sending | Proves delivery to a phone. Costs money and needs DLT registration. | Rejected for stage 1 |

Chosen by the owner: no real sending (read from their "yes" to the test inbox)
and one API of our own.

## Design

Everything below is the builder's proposal, for the owner to correct.

### Parts

- **Accounts and keys:** registration, login, API keys. Keys are shown once,
  stored hashed and can be revoked.
- **Templates:** each account manages its own.
- **Validation:** pure functions for numbers, templates and message length, with
  no web or database code.
- **Sending:** validates, then hands the message to a provider interface. Stage 1
  has one provider, `CaptureProvider`, which sends nothing and decides a
  simulated status.
- **Inbox:** list, read and clear captured messages.

### Architecture

One FastAPI application and one MongoDB database.

```mermaid
flowchart LR
    App[Developer's app or tests] -->|HTTPS, API key| API
    Dev[Developer] -->|Swagger UI, JWT or API key| API
    subgraph API[FastAPI application]
        R[Routers] --> S[Services]
        S --> V[Validation rules]
        S --> P[Provider interface]
        P --> C[CaptureProvider]
        S --> Repo[Database layer]
    end
    Repo --> DB[(MongoDB)]
```

Layers, each depending only on those below it:

| Layer | Job |
|---|---|
| Routers | HTTP only: read the request, check auth and rate limit, shape the response |
| Services | The steps of each action, such as sending |
| Validation, providers | Rules and the send interface. Neither touches HTTP or the database |
| Database layer | MongoDB collections, indexes and queries, always filtered by account |

Path of a send:

```mermaid
sequenceDiagram
    participant A as Developer's app
    participant R as Router
    participant S as Send service
    participant V as Validation
    participant P as CaptureProvider
    participant D as Database
    A->>R: POST /v1/sms/send
    R->>R: check API key and rate limit
    R->>S: send request
    S->>D: find template for this account
    S->>V: check number, template, text
    alt checks pass
        S->>P: send
        P-->>S: simulated delivery status
        S->>D: save as captured
        R-->>A: 201 captured
    else checks fail
        S->>D: save as rejected with reasons
        R-->>A: 422 rejected
    end
```

Folder layout (proposed):

```
app/
  main.py          application setup
  core/            settings, security, rate limit, errors
  api/             routers: auth, api_keys, templates, sms, inbox
  services/        accounts, templates, sending, inbox
  validation/      phone, template, segments
  providers/       base, capture
  db/              connection, indexes
tests/
docker-compose.yml
Dockerfile
```

How it grows: a real gateway is a new class in `providers/`. Real sending is slow
and can fail, so that stage adds Celery and Redis between the send service and the
provider, plus delivery-report endpoints. A React dashboard would use the same API.

### Data

MongoDB collections, with string UUIDs as `_id`:

- `users`: email, password hash.
- `api_keys`: user, name, prefix, hash, revoked time.
- `templates`: user, name, PE ID, header, DLT template ID, category, content,
  active flag. DLT template ID is unique per user.
- `messages`: user, API key, template (if found), number, header, text, result
  (`captured` or `rejected`), delivery status, errors, segment count, created time.

PE IDs and headers are fields on the template, so one call sets everything up.
They can become their own collections when real gateways arrive.

### Endpoints

| Endpoint | Auth |
|---|---|
| `POST /v1/auth/register`, `POST /v1/auth/login` | none |
| `POST`, `GET`, `DELETE /v1/api-keys` | JWT |
| `POST`, `GET`, `PUT`, `DELETE /v1/templates` | API key (`X-API-Key`) |
| `POST /v1/sms/send` | API key |
| `GET /v1/test/messages`, `GET /v1/test/messages/{id}` | API key |
| `DELETE /v1/test/messages` | API key |

The inbox list filters by number, result, delivery status, template ID and
"created after", newest first, with paging.

### Sending

Request: `to`, `template_id` (the DLT template ID), and exactly one of:

- `variables`: a list of values, which the API places into the template.
- `message`: the finished text, which the API matches against the template. This
  tests what the developer's app really builds.

```json
{ "to": "9876543210", "template_id": "1107160000000000001", "variables": ["4821", "5"] }
```

Success returns `201` with `id`, `result: "captured"`, the final text and the
segment count.

A DLT check failure (unknown or inactive template, bad number, text mismatch,
wrong variable count, variable too long) returns `422` with `id`,
`result: "rejected"` and a list of error codes with plain explanations. It is
stored in the inbox. Malformed requests and bad API keys are not stored.

### Validation rules

- **Number:** Indian mobile, 10 digits starting 6 to 9, optional `91` or `+91`.
  Stored as `+91XXXXXXXXXX`.
- **Template content:** variables are written `{#var#}`. Each takes 1 to 30
  characters. All other text must match exactly, including spaces and case.
- **Category:** transactional, service implicit, service explicit, promotional.
- **Header:** 6 digits for promotional; 6 letters for the other categories.
- **PE ID and template ID:** digits only, 10 to 30 long.
- **Segments:** GSM 7-bit 160 characters (153 each when split); otherwise Unicode
  70 (67 each when split).

The variable, header and ID rules are from general knowledge of DLT and have not
been checked against current TRAI or operator documents. Check them before
relying on them. Keep them in one module so they are easy to change.

### Simulated delivery

The recipient number chooses the outcome, so application code needs no test flags:

| Number | Delivery status |
|---|---|
| `9000000002` | `failed` |
| `9000000003` | `pending` (stays pending) |
| any other valid number | `delivered` |

Rejected messages have no delivery status.

### Safety

- Rate limit of 60 requests a minute per API key, and per IP address for register
  and login. Held in memory, which suits a single instance.
- Messages are removed after 7 days by a MongoDB TTL index, as they may hold
  phone numbers and OTPs.
- Message text, numbers, passwords and keys are never written to logs.
- Errors share one shape: `{ "error": { "code", "message", "details" } }`.

### Testing

Pytest: unit tests for the validation rules, and API tests covering the full flow, rejections, revoked keys and account isolation. API tests use mongomock, an in-memory
stand-in, by default, and a real MongoDB when `TEST_MONGODB_URL` is set.

### Documentation

README with a quick start and send examples in curl, Python and C#. Request and
response examples in Swagger.

## Done when

On a fresh machine, `docker compose up` followed by the README steps ends with a
captured message visible in the inbox, a wrong message shown as rejected with its
reason, and all tests passing.

## Left to the builder

Library choices not named above, error code names, page sizes, and small changes
to the folder layout.
