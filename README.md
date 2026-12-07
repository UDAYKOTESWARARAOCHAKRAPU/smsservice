# SMS Test Inbox API

Check that your application sends the right SMS, without sending any.

Your app calls this API the way it would call an SMS service. Each message is
checked against your DLT-approved template and stored in a **test inbox** for 7
days. **Nothing is ever sent to a real phone.** Use it from any language, by hand
or from automated tests.

> The DLT format checks come from general knowledge of India's DLT system and have
> not been verified against current TRAI or operator documents. Passing them here
> is **not DLT approval**.

## Quick start

### With Docker

```bash
cp .env.example .env          # then set JWT_SECRET: random, at least 32 characters
docker compose up --build
```

Open <http://localhost:8000/docs> for the interactive API documentation.

### Without Docker

You need Python 3.12+ and a MongoDB, either installed locally or a free
[MongoDB Atlas](https://www.mongodb.com/atlas) cluster.

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows; on macOS/Linux: source .venv/bin/activate
pip install -e .
cp .env.example .env          # set JWT_SECRET, and MONGODB_URL if not local
uvicorn app.main:create_app --factory --no-access-log
```

## Walkthrough (curl)

```bash
BASE=http://localhost:8000

# 1. Create an account and log in
curl -X POST $BASE/v1/auth/register -H "Content-Type: application/json" \
  -d '{"email":"dev@example.com","password":"a-long-password"}'
TOKEN=$(curl -s -X POST $BASE/v1/auth/login -H "Content-Type: application/json" \
  -d '{"email":"dev@example.com","password":"a-long-password"}' | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

# 2. Create an API key (the key is shown only once)
KEY=$(curl -s -X POST $BASE/v1/api-keys -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" -d '{"name":"my app"}' | python -c "import sys,json;print(json.load(sys.stdin)['key'])")

# 3. Add your DLT template. Write each variable as {#var#}
curl -X POST $BASE/v1/templates -H "X-API-Key: $KEY" -H "Content-Type: application/json" -d '{
  "name": "Login OTP",
  "pe_id": "1101234567890123456",
  "header": "ABCDEF",
  "dlt_template_id": "1107160000000000001",
  "category": "transactional",
  "content": "Your OTP is {#var#}. Valid for {#var#} min."
}'

# 4. Send: give the variable values...
curl -X POST $BASE/v1/sms/send -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
  -d '{"to":"9876543210","template_id":"1107160000000000001","variables":["4821","5"]}'

# ...or the finished text your app built, which is checked against the template
curl -X POST $BASE/v1/sms/send -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
  -d '{"to":"9876543210","template_id":"1107160000000000001","message":"Your OTP is 4821. Valid for 5 min."}'

# 5. Look in the inbox
curl "$BASE/v1/test/messages?to=9876543210" -H "X-API-Key: $KEY"
```

A message that passes returns `201`:

```json
{
  "id": "6f1c…",
  "to": "+919876543210",
  "header": "ABCDEF",
  "text": "Your OTP is 4821. Valid for 5 min.",
  "template_id": "1107160000000000001",
  "result": "captured",
  "delivery_status": "delivered",
  "errors": [],
  "segments": 1,
  "created_at": "2026-12-07T10:15:02.123000Z"
}
```

A message that fails a DLT check returns `422`. It is still stored in the inbox,
with the reasons:

```json
{
  "error": {
    "code": "message_rejected",
    "message": "The message failed DLT checks. See details.errors.",
    "details": {
      "id": "a82e…",
      "result": "rejected",
      "delivery_status": null,
      "errors": [{"code": "content_mismatch", "message": "The message does not match the template. …"}],
      "...": "…"
    }
  }
}
```

## Sending from your code

**Python**

```python
import httpx

r = httpx.post(
    "http://localhost:8000/v1/sms/send",
    headers={"X-API-Key": "sk_test_..."},
    json={"to": "9876543210", "template_id": "1107160000000000001", "variables": ["4821", "5"]},
)
print(r.status_code, r.json())
```

**C# (.NET)**

```csharp
using System.Net.Http.Json;

var http = new HttpClient { BaseAddress = new Uri("http://localhost:8000") };
http.DefaultRequestHeaders.Add("X-API-Key", "sk_test_...");
var response = await http.PostAsJsonAsync("/v1/sms/send", new {
    to = "9876543210",
    template_id = "1107160000000000001",
    variables = new[] { "4821", "5" }
});
Console.WriteLine($"{(int)response.StatusCode} {await response.Content.ReadAsStringAsync()}");
```

**In automated tests:** call `DELETE /v1/test/messages` at the start, run the code
under test, then assert on `GET /v1/test/messages`.

## Endpoints

| Endpoint | Auth | Purpose |
|---|---|---|
| `POST /v1/auth/register` | none | Create an account |
| `POST /v1/auth/login` | none | Get a token (valid 60 minutes) |
| `POST /v1/api-keys`, `GET /v1/api-keys`, `DELETE /v1/api-keys/{id}` | Bearer token | Create, list, revoke keys |
| `POST /v1/templates`, `GET /v1/templates`, `GET/PUT/DELETE /v1/templates/{id}` | `X-API-Key` | Manage DLT templates |
| `POST /v1/sms/send` | `X-API-Key` | Validate and capture one SMS |
| `GET /v1/test/messages` | `X-API-Key` | Inbox; filters `to`, `result`, `delivery_status`, `template_id`, `created_after`, `limit`, `offset` |
| `GET /v1/test/messages/{id}` | `X-API-Key` | One message |
| `DELETE /v1/test/messages` | `X-API-Key` | Clear your inbox |

Every error has the same shape: `{"error": {"code", "message", "details"}}`.
Requests are limited to 60 a minute per API key, and per IP address for the
account endpoints; over the limit you get `429` with `Retry-After: 60`.

## Simulated delivery

| Recipient | `delivery_status` |
|---|---|
| `9000000002` | `failed` |
| `9000000003` | `pending` (stays pending) |
| any other valid number | `delivered` |

## Validation rules

| What | Rule |
|---|---|
| Number | Indian mobile: 10 digits starting 6–9; may start with `+91`, `91` or `0`; spaces and hyphens ignored |
| Template text | Variables are `{#var#}`, each 1–30 characters. Everything else must match exactly, including spaces, punctuation and case |
| Category | `transactional`, `service_implicit`, `service_explicit`, `promotional` |
| Header | 6 letters; 6 digits for promotional |
| PE ID, template ID | 10–30 digits |
| Segments | GSM 7-bit: 160 characters (153 per part when split). Otherwise Unicode: 70 (67 per part) |

All DLT rules live in `app/validation/dlt.py` and `app/validation/template.py`,
so they are easy to correct.

## Privacy

Messages are deleted automatically after 7 days (`MESSAGE_RETENTION_DAYS`). The
server never logs message text, phone numbers, passwords or keys.

## Development

```bash
pip install -e ".[dev]"
python -m pytest                                   # uses an in-memory MongoDB stand-in
TEST_MONGODB_URL=mongodb://localhost:27017 python -m pytest   # against a real MongoDB
```

Layout: `app/api` (HTTP routes), `app/services` (what each action does),
`app/validation` (DLT rules), `app/providers` (the send interface; stage 1 has
only `CaptureProvider`, which sends nothing), `app/db` (MongoDB setup).

Design and plan: `docs/superpowers/specs/` and `docs/superpowers/plans/`.
