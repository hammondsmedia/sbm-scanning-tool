# SBM Scanning Tool

Internal lead-capture, enrichment, and outreach app for marketing agencies.

A team member photographs a business sign (storefront, car decal, billboard) → the app extracts contact info via OCR → an AI enrichment agent finds the top 3 matching websites with evidence → the user reviews and approves → an SMS outreach message is drafted and sent with manual approval.

---

## Architecture

```
Mobile (Expo/React Native)
    ↓ multipart image upload
FastAPI (Python)
    ↓ enqueues OCR job
Celery + Redis Worker
    ↓ OCR via Google Cloud Vision
    ↓ Enrichment via Google Places + SerpAPI
    ↓ stores results in PostgreSQL
    ↓ images in MinIO (local) or S3
Mobile polls for status → Review → Approve → SMS via Twilio
```

---

## Prerequisites

- Docker + Docker Compose
- Python 3.11+
- Node.js 18+ + npm
- Expo CLI: `npm install -g expo-cli`
- (Optional) ngrok for Twilio webhooks

---

## Quick Start (Local Dev)

### 1. Clone & configure

```bash
git clone <repo-url>
cd sbm-scanning-tool

# Copy and fill environment files
cp server/.env.example server/.env
cp mobile/.env.example mobile/.env
```

Edit `server/.env` with your API keys (see [API Keys](#api-keys) below).

### 2. Start infrastructure (Postgres + Redis + MinIO)

```bash
docker compose up -d postgres redis minio
```

Wait for services to be healthy:
```bash
docker compose ps
```

### 3. Install server dependencies

```bash
cd server
pip install -r requirements.txt
cd ..
```

### 4. Run database migrations

```bash
make migrate
# or: cd server && alembic upgrade head
```

### 5. Seed the database (create admin user)

```bash
make seed
# or: cd server && python -m app.seed
# Creates: admin@sbm.internal / admin123
```

### 6. Start the API server

```bash
make dev-api
# or: cd server && uvicorn app.main:app --reload --port 8000
```

API will be at: http://localhost:8000
Docs at: http://localhost:8000/docs

### 7. Start the Celery worker

In a new terminal:
```bash
make dev-worker
# or: cd server && celery -A app.workers.celery_app worker --loglevel=info
```

### 8. Install mobile dependencies

```bash
cd mobile && npm install
```

### 9. Start the Expo app

```bash
cd mobile && npx expo start
```

- Press `a` for Android emulator
- Press `i` for iOS simulator
- Scan QR code with Expo Go app on your phone

For physical device testing, update `mobile/.env`:
```
EXPO_PUBLIC_API_URL=http://YOUR_LOCAL_IP:8000
```

---

## Testing Twilio Webhooks Locally (ngrok)

Twilio needs a public URL to send webhook callbacks.

```bash
# Install ngrok: https://ngrok.com
ngrok http 8000
```

Copy the HTTPS URL (e.g. `https://abc123.ngrok.io`) and configure it in your Twilio console:

1. Go to Twilio Console → Phone Numbers → Your number
2. Set "A MESSAGE COMES IN" webhook to: `https://abc123.ngrok.io/webhooks/twilio`
3. Method: HTTP POST

Test STOP handling:
```bash
# Simulate inbound STOP reply (replace values)
curl -X POST http://localhost:8000/webhooks/twilio \
  -d "From=%2B12125551234&To=%2B19175559999&Body=STOP&MessageSid=SM123"
```

---

## Running Tests

```bash
make test
# or: cd server && pytest tests/ -v
```

Tests cover:
- Phone number normalization (E.164 conversion, formatting variants)
- Candidate scoring algorithm (phone match, name fuzzy match, conflicts)
- URL normalization (tracking param removal, scheme canonicalization)

---

## API Keys Setup

### Google Cloud Vision (OCR)

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a project and enable **Cloud Vision API**
3. Create a Service Account with "Cloud Vision API User" role
4. Download the JSON key file
5. Set in `server/.env`:
   ```
   GOOGLE_CLOUD_VISION_CREDENTIALS_JSON={"type":"service_account","project_id":"..."}
   ```
   (paste the entire JSON as a single line)

### Google Maps / Places API

1. In Google Cloud Console, enable **Places API** and **Maps JavaScript API**
2. Create an API key and restrict it to your server IP
3. Set in `server/.env`:
   ```
   GOOGLE_MAPS_API_KEY=AIzaSy...
   ```

### SerpAPI (Web Search)

1. Sign up at [serpapi.com](https://serpapi.com)
2. Copy your API key
3. Set in `server/.env`:
   ```
   SERPAPI_KEY=your_key_here
   ```

### Twilio SMS

1. Sign up at [twilio.com](https://www.twilio.com)
2. Get a phone number capable of SMS
3. Set in `server/.env`:
   ```
   TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
   TWILIO_AUTH_TOKEN=your_auth_token
   TWILIO_FROM_NUMBER=+1XXXXXXXXXX
   ```

### SendGrid Email (Optional)

1. Sign up at [sendgrid.com](https://sendgrid.com)
2. Create an API key with "Mail Send" permission
3. Set in `server/.env`:
   ```
   SENDGRID_API_KEY=SG.xxxxxxx
   ENABLE_EMAIL=true
   ```

---

## Using Docker Compose (Full Stack)

Run everything including API and worker:

```bash
# Copy env file for docker
cp server/.env.example server/.env
# Edit server/.env

docker compose up -d
docker compose exec api alembic upgrade head
docker compose exec api python -m app.seed
```

Access:
- API: http://localhost:8000
- API Docs: http://localhost:8000/docs
- MinIO Console: http://localhost:9001 (minioadmin/minioadmin)
- Flower (Celery monitor): http://localhost:5555

---

## User Flow

1. **Login**: Enter email/password or use `internal` / passcode
2. **New Scan**: Tap `+` → Camera opens → Take photo of business sign
3. **Preview**: Review photo → Optional crop → Tap "Use Photo"
4. **Processing**: App shows progress (Uploading → OCR → Enrichment)
5. **Lead Detail**: Review extracted info + top 3 candidate sites with scores
6. **Edit** (optional): Correct any mis-extracted fields
7. **Approve/Reject**: Choose a candidate site (or none) → Approve
8. **SMS**: Tap "Draft & Send SMS" → Edit template → Send (manual approval)
9. **Replies**: Inbound replies appear in message thread; STOP auto-suppresses

---

## Compliance Guardrails

- **STOP suppression**: Inbound STOP/UNSUBSCRIBE/CANCEL/QUIT automatically:
  - Adds number to suppression list
  - Sets `lead.do_not_contact = true`
  - Prevents future outbound SMS
- **Rate limits**: Global (200/day) + per-user (50/day), configurable via env
- **Manual approval**: No SMS sent without explicit user approval
- **Audit log**: All approvals and sends logged with user ID + timestamp
- **Twilio signature validation**: Webhook validates `X-Twilio-Signature` in production

---

## Environment Variables Reference

### server/.env

| Variable | Required | Description |
|----------|----------|-------------|
| `DATABASE_URL` | ✅ | PostgreSQL connection string |
| `REDIS_URL` | ✅ | Redis connection string |
| `SECRET_KEY` | ✅ | JWT signing secret (use `openssl rand -hex 32`) |
| `S3_ENDPOINT_URL` | ⬜ | MinIO/S3 endpoint (leave blank for AWS S3) |
| `S3_ACCESS_KEY` | ✅ | S3/MinIO access key |
| `S3_SECRET_KEY` | ✅ | S3/MinIO secret key |
| `S3_BUCKET` | ✅ | S3 bucket name |
| `GOOGLE_CLOUD_VISION_CREDENTIALS_JSON` | ✅ | Vision API service account JSON |
| `GOOGLE_MAPS_API_KEY` | ✅ | Google Maps/Places API key |
| `SERPAPI_KEY` | ✅ | SerpAPI key for web search |
| `TWILIO_ACCOUNT_SID` | ✅ | Twilio account SID |
| `TWILIO_AUTH_TOKEN` | ✅ | Twilio auth token |
| `TWILIO_FROM_NUMBER` | ✅ | Twilio phone number (E.164) |
| `AGENCY_NAME` | ✅ | Your agency name (used in SMS templates) |
| `AGENCY_URL` | ✅ | Your agency website |
| `GLOBAL_DAILY_SMS_LIMIT` | ⬜ | Max SMS per day globally (default: 200) |
| `USER_DAILY_SMS_LIMIT` | ⬜ | Max SMS per user per day (default: 50) |
| `INTERNAL_PASSCODE` | ⬜ | Shared passcode for `internal` user |
| `ENABLE_EMAIL` | ⬜ | Enable email outreach (default: false) |

### mobile/.env

| Variable | Description |
|----------|-------------|
| `EXPO_PUBLIC_API_URL` | Backend API URL (default: http://localhost:8000) |

---

## Project Structure

```
sbm-scanning-tool/
├── docker-compose.yml      # Infrastructure services
├── Makefile                # Common commands
├── README.md
├── server/
│   ├── app/
│   │   ├── main.py         # FastAPI app
│   │   ├── config.py       # Settings
│   │   ├── database.py     # DB session
│   │   ├── deps.py         # Auth dependencies
│   │   ├── auth/           # JWT auth
│   │   ├── models/         # SQLAlchemy ORM models
│   │   ├── schemas/        # Pydantic schemas
│   │   ├── routers/        # API endpoints
│   │   ├── services/       # OCR, enrichment, Twilio, storage
│   │   └── workers/        # Celery tasks
│   ├── alembic/            # DB migrations
│   ├── tests/              # Unit tests
│   └── requirements.txt
└── mobile/
    ├── app/                # Expo Router screens
    ├── components/         # Reusable UI components
    ├── hooks/              # Custom React hooks
    ├── services/           # API client
    ├── store/              # Zustand state
    └── types/              # TypeScript interfaces
```
