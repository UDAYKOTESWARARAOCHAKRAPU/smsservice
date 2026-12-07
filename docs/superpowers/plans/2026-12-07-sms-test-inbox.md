# SMS Test Inbox API Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A FastAPI service where developers register, get an API key, add DLT templates and call `POST /v1/sms/send`. Nothing is sent: each message is validated, stored as `captured` or `rejected`, and readable from a test inbox.

**Architecture:** One FastAPI app with routers → services → (validation, providers, database layer). Validation and providers are pure Python with no HTTP or database code. Stage 1 has one provider, `CaptureProvider`, which sends nothing and returns a simulated delivery status. Data lives in MongoDB.

**Tech Stack:** Python 3.12+, FastAPI, Pydantic v2 + pydantic-settings, PyMongo (sync), PyJWT, argon2-cffi, email-validator, uvicorn; dev: pytest, httpx, mongomock.

**Spec:** `docs/superpowers/specs/2026-12-07-sms-test-inbox-design.md`

## Global Constraints

- Nothing in this codebase may send a real SMS or call an external SMS service.
- Every query on `api_keys`, `templates`, `messages` filters by the caller's `user_id`. Another account's record answers `404`, never `403`.
- Every error response body is `{"error": {"code": str, "message": str, "details": any}}`.
- Message text, phone numbers, passwords, API keys and JWTs are never written to logs.
- Documents use string UUIDs (`str(uuid.uuid4())`) as `_id`; API responses expose them as `id`.
- Timestamps are stored as naive UTC datetimes, produced only by `app.core.clock.utcnow()`. Incoming aware datetimes are converted to naive UTC before use.
- Settings (env vars): `MONGODB_URL` (default `mongodb://localhost:27017`), `MONGODB_DB` (default `sms_test_inbox`), `JWT_SECRET` (required, no default), `JWT_EXPIRE_MINUTES=60`, `RATE_LIMIT_PER_MINUTE=60`, `MESSAGE_RETENTION_DAYS=7`.
- Tests use `mongomock.MongoClient()` unless `TEST_MONGODB_URL` is set, in which case they use a real MongoDB with a fresh database per test (dropped afterwards). Docker and MongoDB are not yet installed on the dev machine.
- Commands assume the virtualenv is active (`.venv\Scripts\activate` on Windows).

## Review Focus

1. Templates with regex characters in their fixed text (`Rs.`, `(`, `?`, `*`, `+`): matching treats them literally. Test in Task 3.
2. Variable values containing regex characters or the text `{#var#}`: rendering inserts them literally and matching still works. Test in Task 3.
3. Unicode messages (Hindi, Telugu): segment count uses 70/67, and matching works on non-ASCII text. Tests in Tasks 2, 3 and 7.
4. Numbers written `98765 43210`, `98765-43210`, `09876543210`, `+91 98765 43210`: all normalise to `+919876543210` (builder's call: spaces, hyphens and one leading `0` are accepted). Tests in Tasks 2 and 8.
5. `created_after` given with an offset (`2026-12-07T10:00:00+05:30`): compared as UTC `04:30`. Test in Task 8.

---

## File Structure

```
pyproject.toml, .gitignore, .env.example
app/main.py                        create_app(), module-level `app`
app/core/config.py                 Settings
app/core/clock.py                  utcnow(), to_naive_utc()
app/core/errors.py                 AppError + exception handlers
app/core/security.py               password hashing, JWT, API key generation/hashing
app/core/rate_limit.py             RateLimiter
app/core/logging.py                request logging middleware
app/db/mongo.py                    client/database setup, get_db dependency
app/db/indexes.py                  ensure_indexes()
app/api/deps.py                    current_user (JWT), current_api_key, rate-limit deps
app/api/health.py, auth.py, api_keys.py, templates.py, sms.py, inbox.py
app/schemas/                       Pydantic request/response models, one file per router
app/services/accounts.py, templates.py, sending.py, inbox.py
app/validation/errors.py, phone.py, segments.py, template.py, dlt.py
app/providers/base.py, capture.py
tests/conftest.py, tests/validation/*, tests/api/*
Dockerfile, docker-compose.yml, README.md
```

---

### Task 1: Project skeleton, settings, database, errors, health check

**Files:**
- Create: `pyproject.toml`, `.gitignore`, `.env.example`, `app/__init__.py`, `app/main.py`, `app/core/config.py`, `app/core/clock.py`, `app/core/errors.py`, `app/db/mongo.py`, `app/db/indexes.py`, `app/api/health.py`, `tests/conftest.py`, `tests/api/test_health.py`, `tests/test_indexes.py`

**Interfaces:**
- Produces:
  - `Settings(BaseSettings)` with the fields in Global Constraints; `get_settings() -> Settings`.
  - `utcnow() -> datetime` (naive UTC); `to_naive_utc(dt: datetime) -> datetime` (aware → naive UTC; naive returned unchanged).
  - `AppError(Exception)`: `__init__(self, status_code: int, code: str, message: str, details: Any = None, headers: dict | None = None)`; `register_error_handlers(app)` rendering `AppError`, `RequestValidationError` (422, code `invalid_request`, details = pydantic errors made JSON-safe) and `StarletteHTTPException` (code `http_<status>`) in the error shape.
  - `create_app(settings: Settings | None = None, client: MongoClient | None = None) -> FastAPI`: uses the given client or `MongoClient(settings.mongodb_url)`; stores `app.state.db = client[settings.mongodb_db]`; calls `ensure_indexes(app.state.db, settings)` in the lifespan; registers handlers and routers.
  - `app/main.py` exposes `app` for uvicorn via a factory: run with `uvicorn app.main:create_app --factory`, so importing the module needs no env vars.
  - `get_db(request) -> Database` in `app/db/mongo.py`.
  - `ensure_indexes(db, settings) -> None`: `users.email` unique; `api_keys.key_hash` unique; `api_keys.user_id`; `templates (user_id, dlt_template_id)` unique; `messages (user_id, created_at desc)`; TTL index on `messages.created_at` with `expireAfterSeconds = settings.message_retention_days * 86400`.
  - Fixtures in `tests/conftest.py`: `settings` (with `JWT_SECRET="test-secret"`), `mongo_client` (mongomock or real per Global Constraints), `app`, `client` (`TestClient` used as a context manager so the lifespan runs), `db` (`app.state.db`).

- [ ] **Step 1:** Create the venv, write `pyproject.toml` (deps from Tech Stack; dev extras), `pip install -e ".[dev]"`. Expected: install succeeds.
- [ ] **Step 2: Write failing tests**

```python
# tests/api/test_health.py
def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}

def test_unknown_route_uses_error_shape(client):
    r = client.get("/nope")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "http_404"

# tests/test_indexes.py
def test_messages_ttl_index(client, db, settings):
    info = db.messages.index_information()
    ttl = [i for i in info.values() if "expireAfterSeconds" in i]
    assert len(ttl) == 1 and ttl[0]["key"] == [("created_at", 1)]
    assert ttl[0]["expireAfterSeconds"] == settings.message_retention_days * 86400

def test_unique_indexes(client, db):
    assert any(i.get("unique") and i["key"] == [("email", 1)] for i in db.users.index_information().values())
    assert any(i.get("unique") and i["key"] == [("user_id", 1), ("dlt_template_id", 1)]
               for i in db.templates.index_information().values())
```

- [ ] **Step 3:** Run `python -m pytest -v`. Expected: FAIL (import errors).
- [ ] **Step 4:** Implement the Produces list. `GET /health` returns `{"status": "ok"}`.
- [ ] **Step 5:** Run `python -m pytest -v`. Expected: 4 passed.
- [ ] **Step 6: Commit** `git add -A && git commit -m "feat: project skeleton with mongodb, error shape and health check"`

---

### Task 2: Phone and segment validation

**Files:**
- Create: `app/validation/__init__.py`, `app/validation/errors.py`, `app/validation/phone.py`, `app/validation/segments.py`
- Test: `tests/validation/test_phone.py`, `tests/validation/test_segments.py`

**Interfaces:**
- Produces:
  - `class ValidationFailure(Exception)` with attributes `code: str`, `message: str`; `__init__(self, code, message)`.
  - `normalize_indian_mobile(raw: str) -> str`: returns `+91XXXXXXXXXX`; raises `ValidationFailure("invalid_number", ...)`.
  - `count_segments(text: str) -> int`; `is_gsm7(text: str) -> bool`.

- [ ] **Step 1: Write failing tests**

```python
@pytest.mark.parametrize("raw", ["9876543210", "919876543210", "+919876543210",
    "98765 43210", "98765-43210", "09876543210", "+91 98765 43210"])
def test_normalizes(raw):
    assert normalize_indian_mobile(raw) == "+919876543210"

@pytest.mark.parametrize("raw", ["5876543210", "987654321", "98765432101", "abcdefghij",
    "", "+449876543210", "0919876543210"])
def test_rejects(raw):
    with pytest.raises(ValidationFailure) as e:
        normalize_indian_mobile(raw)
    assert e.value.code == "invalid_number"

def test_segments_gsm():
    assert count_segments("a" * 160) == 1
    assert count_segments("a" * 161) == 2
    assert count_segments("a" * 306) == 2
    assert count_segments("a" * 307) == 3

def test_segments_gsm_extension_chars_count_double():
    assert count_segments("{" * 80) == 1
    assert count_segments("{" * 81) == 2

def test_segments_unicode():
    assert count_segments("न" * 70) == 1
    assert count_segments("న" * 71) == 2
    assert count_segments("न" * 134) == 2
    assert count_segments("न" * 135) == 3

def test_empty_is_one_segment():
    assert count_segments("") == 1
```

- [ ] **Step 2:** Run `python -m pytest tests/validation -v`. Expected: FAIL (import error).
- [ ] **Step 3:** Implement. Phone: strip spaces and hyphens; accept `+91` + 10, `91` + 10, `0` + 10, or 10 digits; the 10 digits must match `[6-9]\d{9}`. Segments: GSM-7 basic set counts 1 septet per char, extension set counts 2; any other char makes the text Unicode (70 single / 67 per part). GSM: 160 single / 153 per part.

```python
GSM7_BASIC = ("@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?"
              "¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà")
GSM7_EXTENSION = "^{}\\[~]|€\f"
```

- [ ] **Step 4:** Run `python -m pytest tests/validation -v`. Expected: all pass.
- [ ] **Step 5: Commit** `git commit -m "feat: indian mobile number and sms segment validation"`

---

### Task 3: Template and DLT field validation

**Files:**
- Create: `app/validation/template.py`, `app/validation/dlt.py`
- Test: `tests/validation/test_template.py`, `tests/validation/test_dlt.py`

**Interfaces:**
- Consumes: `ValidationFailure` (Task 2).
- Produces:
  - `VARIABLE_TOKEN = "{#var#}"`, `MAX_VARIABLE_LENGTH = 30`
  - `count_variables(content: str) -> int`
  - `render(content: str, variables: list[str]) -> str`: raises `variable_count_mismatch`, `variable_empty`, `variable_too_long`.
  - `match(content: str, message: str) -> list[str]`: returns the variable values; raises `content_mismatch` or `variable_too_long`.
  - `CATEGORIES = ("transactional", "service_implicit", "service_explicit", "promotional")`
  - `check_category(value: str) -> str` (`invalid_category`); `check_header(category: str, header: str) -> str` (returns uppercased; `invalid_header`); `check_dlt_id(value: str, field: str) -> str` (`invalid_pe_id` when `field == "pe_id"`, else `invalid_template_id`); `check_content(content: str) -> str` (`invalid_content` if empty or whitespace only).

- [ ] **Step 1: Write failing tests**

```python
T = "Your OTP is {#var#}. Valid for {#var#} min."

def test_render():
    assert render(T, ["4821", "5"]) == "Your OTP is 4821. Valid for 5 min."

@pytest.mark.parametrize("vars_, code", [(["4821"], "variable_count_mismatch"),
    (["", "5"], "variable_empty"), (["x" * 31, "5"], "variable_too_long")])
def test_render_errors(vars_, code):
    with pytest.raises(ValidationFailure) as e: render(T, vars_)
    assert e.value.code == code

def test_render_inserts_values_literally():
    assert render("Hi {#var#}", ["{#var#} $1 \\1"]) == "Hi {#var#} $1 \\1"

def test_match_returns_values():
    assert match(T, "Your OTP is 4821. Valid for 5 min.") == ["4821", "5"]

@pytest.mark.parametrize("msg", ["Your OTP is 4821. Valid for 5 mins.",
    "your OTP is 4821. Valid for 5 min.", "Your OTP is 4821. Valid for 5 min. ",
    "Your OTP is . Valid for 5 min."])
def test_match_mismatch(msg):
    with pytest.raises(ValidationFailure) as e: match(T, msg)
    assert e.value.code == "content_mismatch"

def test_match_variable_too_long():
    with pytest.raises(ValidationFailure) as e: match(T, f"Your OTP is {'1'*31}. Valid for 5 min.")
    assert e.value.code == "variable_too_long"

def test_match_regex_chars_in_template_are_literal():
    t = "Pay Rs.{#var#} (due {#var#})? Reply *YES*+"
    assert match(t, "Pay Rs.500 (due today)? Reply *YES*+") == ["500", "today"]
    with pytest.raises(ValidationFailure): match(t, "Pay RsX500 (due today)? Reply *YES*+")

def test_match_value_with_special_chars():
    assert match("Code {#var#} end", "Code a.*(b)$ end") == ["a.*(b)$"]

def test_match_unicode():
    assert match("आपका OTP {#var#} है", "आपका OTP 4821 है") == ["4821"]

def test_template_without_variables():
    assert render("Hello", []) == "Hello" and match("Hello", "Hello") == []
```

`tests/validation/test_dlt.py`: `check_header("transactional", "abcdef") == "ABCDEF"`; `check_header("promotional", "123456") == "123456"`; `invalid_header` for `("transactional", "123456")`, `("promotional", "ABCDEF")`, `("transactional", "ABCDE")`, `("service_implicit", "ABCDEFG")`; `check_dlt_id("1107160000000000001", "template_id")` returns it; `invalid_template_id` for `"123456789"`, `"1"*31`, `"12345abcde"`; `invalid_pe_id` for `"abc"` with `field="pe_id"`; `invalid_category` for `"marketing"`; `invalid_content` for `"   "`.

- [ ] **Step 2:** Run `python -m pytest tests/validation -v`. Expected: new tests FAIL.
- [ ] **Step 3:** Implement. `match`: split content on `VARIABLE_TOKEN`, `re.escape` each literal part, join with `(.+?)`, `re.fullmatch(pattern, message, re.DOTALL)`; no match → `content_mismatch`; then any group longer than 30 → `variable_too_long`. Headers: promotional `^\d{6}$`, others `^[A-Za-z]{6}$`. IDs: `^\d{10,30}$`. Module docstring in `dlt.py`: these rules come from general DLT knowledge and are unverified against current TRAI/operator documents.
- [ ] **Step 4:** Run `python -m pytest tests/validation -v`. Expected: all pass.
- [ ] **Step 5: Commit** `git commit -m "feat: dlt template matching and field validation"`

---

### Task 4: Accounts, login and API keys

**Files:**
- Create: `app/core/security.py`, `app/services/accounts.py`, `app/api/deps.py`, `app/api/auth.py`, `app/api/api_keys.py`, `app/schemas/auth.py`, `app/schemas/api_keys.py`
- Modify: `app/main.py` (routers), `tests/conftest.py` (helpers)
- Test: `tests/api/test_auth.py`, `tests/api/test_api_keys.py`

**Interfaces:**
- Produces:
  - Documents: `users {_id, email (lowercase), password_hash, created_at}`; `api_keys {_id, user_id, name, prefix, key_hash, created_at, revoked_at: datetime | None}`.
  - `hash_password(pw) -> str`, `verify_password(hash, pw) -> bool` (argon2-cffi).
  - `create_access_token(user_id: str, settings) -> str` (HS256, `sub`, `exp`); `decode_access_token(token, settings) -> str` (raises `AppError(401, "invalid_token", ...)`).
  - `generate_api_key() -> str`: `"sk_test_" + secrets.token_urlsafe(32)`; `hash_api_key(key) -> str` (SHA-256 hex); prefix = first 12 chars.
  - Deps: `current_user(...) -> dict` (user document; HTTP Bearer so Swagger shows an Authorize box); `current_api_key(...) -> dict` (api_key document; `X-API-Key` via `APIKeyHeader`; missing, unknown or revoked → `AppError(401, "invalid_api_key", ...)`). `api_key["user_id"]` is the account for all API-key routes.
  - Endpoints:
    - `POST /v1/auth/register` `{email, password}` (password 8–128 chars) → 201 `{id, email}`; duplicate (case-insensitive, via `DuplicateKeyError`) → 409 `email_taken`.
    - `POST /v1/auth/login` `{email, password}` → 200 `{access_token, token_type: "bearer", expires_in}`; wrong → 401 `invalid_credentials` (same for unknown email and wrong password).
    - `POST /v1/api-keys` `{name}` → 201 `{id, name, prefix, key, created_at}` (the only time `key` appears).
    - `GET /v1/api-keys` → `[{id, name, prefix, created_at, revoked_at}]`.
    - `DELETE /v1/api-keys/{id}` → 204 (sets `revoked_at`); other account's or unknown → 404 `not_found`.
  - Test helpers in `conftest.py`: `register_and_login(client, email="dev@example.com") -> str` (token); `create_api_key(client, token, name="test") -> dict` (the 201 body); fixture `api_key -> str` (a ready key for a fresh account).

- [ ] **Step 1: Write failing tests**: register → 201; duplicate `DEV@example.com` → 409 `email_taken`; 7-char password → 422 `invalid_request`; login OK has `token_type == "bearer"`; wrong password and unknown email both → 401 `invalid_credentials`; `GET /v1/api-keys` without token → 401; created key starts `sk_test_` and `prefix == key[:12]`; list items have no `key` field; revoke → 204 and the key's `revoked_at` is set in the list; user B deleting user A's key → 404 `not_found`. (A revoked key being refused is tested in Task 5, the first task with an API-key route.)
- [ ] **Step 2:** Run `python -m pytest tests/api -v`. Expected: new tests FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `python -m pytest -v`. Expected: all pass.
- [ ] **Step 5: Commit** `git commit -m "feat: registration, login and api keys"`

---

### Task 5: Template management

**Files:**
- Create: `app/services/templates.py`, `app/api/templates.py`, `app/schemas/templates.py`
- Modify: `app/main.py`, `tests/conftest.py`
- Test: `tests/api/test_templates.py`

**Interfaces:**
- Consumes: `current_api_key`, `check_category`, `check_header`, `check_dlt_id`, `check_content`, `count_variables`.
- Produces:
  - Document: `templates {_id, user_id, name, pe_id, header, dlt_template_id, category, content, is_active, created_at, updated_at}`.
  - `TemplateIn {name (1–100 chars), pe_id, header, dlt_template_id, category, content, is_active=True}`. A `ValidationFailure` from a `check_*` becomes `AppError(422, failure.code, failure.message, {"field": ...})`.
  - `TemplateOut {id, name, pe_id, header, dlt_template_id, category, content, is_active, variable_count, created_at, updated_at}`.
  - `POST /v1/templates` → 201; duplicate `dlt_template_id` in the same account → 409 `template_exists`.
  - `GET /v1/templates` (newest first), `GET /v1/templates/{id}`, `PUT /v1/templates/{id}` (full replace, same validation and 409), `DELETE /v1/templates/{id}` → 204. Unknown or other account's → 404 `not_found`.
  - Helper `create_template(client, api_key, **overrides) -> dict` with defaults `name="OTP", pe_id="1101234567890123456", header="ABCDEF", dlt_template_id="1107160000000000001", category="transactional", content="Your OTP is {#var#}. Valid for {#var#} min."`.

- [ ] **Step 1: Write failing tests**: create → 201 with `variable_count == 2` and `header == "ABCDEF"` when sent as `"abcdef"`; each of `invalid_header`, `invalid_template_id`, `invalid_pe_id`, `invalid_category`, `invalid_content` → 422 with that `error.code`; duplicate → 409 `template_exists`; same `dlt_template_id` in a second account → 201; account B `GET`/`PUT`/`DELETE` on A's template → 404; update changes content and `variable_count`; delete → 204 then GET → 404; a revoked key on `GET /v1/templates` → 401 `invalid_api_key`; no key → 401 `invalid_api_key`.
- [ ] **Step 2:** Run `python -m pytest tests/api/test_templates.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `python -m pytest -v`. Expected: all pass.
- [ ] **Step 5: Commit** `git commit -m "feat: dlt template management"`

---

### Task 6: Provider interface

**Files:**
- Create: `app/providers/__init__.py`, `app/providers/base.py`, `app/providers/capture.py`
- Test: `tests/test_capture_provider.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) OutgoingSms(to: str, header: str, text: str, dlt_template_id: str, pe_id: str)`
  - `@dataclass(frozen=True) ProviderResult(delivery_status: Literal["delivered", "failed", "pending"], provider_message_id: str | None = None)`
  - `class SmsProvider(Protocol): def send(self, sms: OutgoingSms) -> ProviderResult`
  - `class CaptureProvider`: `+919000000002` → `failed`, `+919000000003` → `pending`, else `delivered`. No I/O.

- [ ] **Step 1: Write failing tests**: the three number → status cases.
- [ ] **Step 2:** Run `python -m pytest tests/test_capture_provider.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run it again. Expected: 3 passed.
- [ ] **Step 5: Commit** `git commit -m "feat: provider interface and capture provider"`

---

### Task 7: Send endpoint

**Files:**
- Create: `app/services/sending.py`, `app/api/sms.py`, `app/schemas/sms.py`, `app/schemas/messages.py`
- Modify: `app/main.py`, `app/api/deps.py`
- Test: `tests/api/test_send.py`

**Interfaces:**
- Consumes: `normalize_indian_mobile`, `render`, `match`, `count_segments`, `SmsProvider`, `CaptureProvider`, `OutgoingSms`, `current_api_key`.
- Produces:
  - Document: `messages {_id, user_id, api_key_id, dlt_template_id, to, header, text, result ("captured"|"rejected"), delivery_status, errors: [{code, message}], segments, created_at}`. `to` is normalised when valid, else the raw input cut to 32 chars; `dlt_template_id` cut to 30 chars.
  - Dep `get_provider() -> SmsProvider` returning `CaptureProvider()`.
  - `SendRequest {to: str (max 32), template_id: str (max 64), variables: list[str] | None (max 50 items), message: str | None (max 2000)}` with a model validator: exactly one of `variables`/`message`, else 422 `invalid_request` (not stored).
  - `MessageOut {id, to, header, text, template_id, result, delivery_status, errors, segments, created_at}` in `app/schemas/messages.py`, plus `message_out(doc: dict) -> MessageOut` (reused by Task 8).
  - `send_sms(db, api_key: dict, req: SendRequest, provider: SmsProvider) -> dict` (the stored message document). Collects all failures, not just the first: number check; template lookup by `(api_key["user_id"], req.template_id)` → `template_not_found` or `template_inactive`; if the template is usable, `render`/`match` failure. No failures → compute segments, call provider, store `captured` with its delivery status. Any failure → store `rejected`, `delivery_status=None`, `text` = rendered/provided text if available else `None`, `segments=None`.
  - `POST /v1/sms/send` → 201 `MessageOut`; rejected → 422 `{"error": {"code": "message_rejected", "message": "...", "details": MessageOut}}` (builder's call: keeps the one error shape; `details` carries `id`, `result: "rejected"` and `errors`).

- [ ] **Step 1: Write failing tests** (template from `create_template`):
  - variables `["4821","5"]`, `to="9876543210"` → 201, `result=="captured"`, `delivery_status=="delivered"`, `to=="+919876543210"`, `text=="Your OTP is 4821. Valid for 5 min."`, `segments==1`, `header=="ABCDEF"`, `template_id=="1107160000000000001"`.
  - `message` matching the template → 201 captured.
  - `to="9000000002"` → `failed`; `"9000000003"` → `pending`.
  - mismatched `message` → 422, `error.code=="message_rejected"`, `details.result=="rejected"`, `details.errors[0].code=="content_mismatch"`, `details.delivery_status is None`.
  - bad number and wrong variable count together → `details.errors` codes include both `invalid_number` and `variable_count_mismatch`.
  - unknown template → `template_not_found`; template with `is_active=False` → `template_inactive`.
  - both `variables` and `message` → 422 `invalid_request`; neither → 422 `invalid_request`.
  - account B sending with A's DLT template ID (B has none) → `template_not_found`.
  - Unicode template `"आपका OTP {#var#} है"` (own `dlt_template_id`) → captured, `segments==1`.
- [ ] **Step 2:** Run `python -m pytest tests/api/test_send.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `python -m pytest -v`. Expected: all pass.
- [ ] **Step 5: Commit** `git commit -m "feat: send endpoint"`

---

### Task 8: Test inbox

**Files:**
- Create: `app/services/inbox.py`, `app/api/inbox.py`
- Modify: `app/main.py`
- Test: `tests/api/test_inbox.py`

**Interfaces:**
- Consumes: `MessageOut`, `message_out`, `normalize_indian_mobile`, `to_naive_utc`.
- Produces:
  - `GET /v1/test/messages` query: `to`, `result`, `delivery_status`, `template_id`, `created_after` (datetime), `limit` (default 50, 1–200), `offset` (default 0, ≥0). `to` is normalised when valid, else compared raw. → `{items: list[MessageOut], total, limit, offset}`, newest first.
  - `GET /v1/test/messages/{id}` → `MessageOut`; other account's or unknown → 404 `not_found`.
  - `DELETE /v1/test/messages` → 204; deletes only the caller's messages.

- [ ] **Step 1: Write failing tests**
  - after one captured and one rejected send, list returns 2 items, newest first, `total==2`.
  - an `invalid_request` send and a send with a bad API key add nothing.
  - filters: `to=98765 43210` finds `+919876543210`; `result=rejected`; `delivery_status=failed`; `template_id`.
  - `created_after`: insert two message documents directly into `db.messages` with `created_at` 2026-12-07 04:00 and 05:00 (naive UTC); `created_after=2026-12-07T10:00:00+05:30` returns only the 05:00 one.
  - paging: 3 messages, `limit=2` → 2 items, `total==3`; `offset=2` → 1 item; `limit=0` → 422 `invalid_request`.
  - get by id works; account B → 404.
  - delete clears A's inbox and leaves B's.
- [ ] **Step 2:** Run `python -m pytest tests/api/test_inbox.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `python -m pytest -v`. Expected: all pass.
- [ ] **Step 5: Commit** `git commit -m "feat: test inbox"`

---

### Task 9: Rate limiting and safe logging

**Files:**
- Create: `app/core/rate_limit.py`, `app/core/logging.py`
- Modify: `app/api/deps.py`, `app/main.py`, routers (add the deps)
- Test: `tests/test_rate_limit.py`, `tests/api/test_rate_limit_api.py`, `tests/api/test_logging.py`

**Interfaces:**
- Produces:
  - `class RateLimiter: __init__(self, limit: int, window_seconds: float = 60, clock: Callable[[], float] = time.monotonic)`; `hit(self, key: str) -> bool` (True = allowed; sliding window, a `deque` of timestamps per key, guarded by `threading.Lock`).
  - `create_app` puts `key_limiter` and `ip_limiter` on `app.state`, both at `settings.rate_limit_per_minute`.
  - Deps: `limit_by_api_key` (key = api key `_id`) on templates, send and inbox routes; `limit_by_ip` (key = `request.client.host`) on register, login and api-key routes (builder's call: api-key routes are limited by IP too). Over limit → `AppError(429, "rate_limited", ..., headers={"Retry-After": "60"})`.
  - `RequestLogMiddleware`: one line per request on logger `app.request`: method, path (no query string), status, duration ms. Nothing else from the request or response.

- [ ] **Step 1: Write failing tests**
  - unit: limit 3 with a fake clock → 3 allowed, 4th denied; after advancing 60 s → allowed; separate keys are independent.
  - API: app built with `RATE_LIMIT_PER_MINUTE=2`; 3rd `GET /v1/templates` → 429 `rate_limited` with `Retry-After`; a second API key still gets 200; 3rd login → 429.
  - logging: `caplog` at DEBUG for all loggers; register, login, send (`to="9876543210"`, OTP `"4821"`), list inbox with `?to=9876543210`; none of `"9876543210"`, `"4821"`, the password, the API key or the JWT appear in `caplog.text`; `"/v1/sms/send"` does.
- [ ] **Step 2:** Run the three test files. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `python -m pytest -v`. Expected: all pass.
- [ ] **Step 5: Commit** `git commit -m "feat: rate limiting and request logging without personal data"`

---

### Task 10: Docker, Swagger examples and README

**Files:**
- Create: `Dockerfile`, `docker-compose.yml`, `.dockerignore`
- Modify: `README.md`, `app/schemas/*.py` (examples), `app/main.py` (title, description, version)
- Test: `tests/api/test_openapi.py`

**Interfaces:**
- Produces:
  - Dockerfile: `python:3.13-slim`, installs the package, runs `uvicorn app.main:create_app --factory --host 0.0.0.0 --port 8000 --no-access-log` (uvicorn's access log would print query strings containing phone numbers).
  - Compose: `mongo` (`mongo:8`, healthcheck `mongosh --quiet --eval "db.adminCommand('ping')"`, named volume) and `api` (port 8000, `depends_on: mongo: condition: service_healthy`, env `MONGODB_URL=mongodb://mongo:27017`, `JWT_SECRET` from `.env`).
  - OpenAPI title `"SMS Test Inbox API"`; description states that nothing is sent to real phones and that passing validation here is not DLT approval.
  - Every request schema has a `json_schema_extra` example; `SendRequest` shows both the `variables` and the `message` form.
  - README: what it is; quick start with Docker (`cp .env.example .env`, `docker compose up`, open `http://localhost:8000/docs`) and without Docker (local MongoDB or a MongoDB Atlas URL in `MONGODB_URL`, then `uvicorn app.main:create_app --factory`); register → login → create key → create template → send → read inbox, in curl; send examples in Python (`httpx`) and C# (`HttpClient`); the simulated numbers table; the validation rules with the "unverified against TRAI documents" note; running tests (mongomock by default, `TEST_MONGODB_URL` for a real MongoDB).

- [ ] **Step 1: Write failing test** `test_openapi.py`: `/openapi.json` title is `"SMS Test Inbox API"`; description contains `"not DLT approval"`; the `SendRequest` schema has examples; paths include `/v1/sms/send`, `/v1/test/messages`, `/v1/templates`, `/v1/api-keys`, `/v1/auth/login`.
- [ ] **Step 2:** Run it. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `python -m pytest -v`. Expected: all pass.
- [ ] **Step 5:** Manual check, only if Docker is installed (otherwise report it as not done): `docker compose up --build`, follow the README, confirm a captured message and a rejected one with its reason in the inbox; then run the tests with `TEST_MONGODB_URL=mongodb://localhost:27017`.
- [ ] **Step 6: Commit** `git commit -m "feat: docker setup, api examples and readme"`
