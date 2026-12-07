# LexiTrack production backend

## Run locally with Docker

```powershell
Copy-Item .env.example .env
docker compose up --build
```

API docs: http://localhost:8000/docs  
Health: http://localhost:8000/health

The API uses PostgreSQL, JWT bearer tokens, per-user ownership checks, and provider adapters. Put real Oxford, Google, OpenAI or Gemini keys only in `backend/.env`; never commit that file.

## Main endpoints

- `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `GET /api/v1/auth/me`
- `GET/POST /api/v1/vocabularies`, `GET/DELETE /api/v1/vocabularies/{id}`
- `GET/POST /api/v1/collections`, `GET /api/v1/collections/{id}/words`
- `GET /api/v1/review/due`, `POST /api/v1/review/submit`
- `GET /api/v1/dictionary/search?q=...`, `POST /api/v1/dictionary/explain`

For production, replace `Base.metadata.create_all` with Alembic migrations, use a strong secret, add refresh-token rotation, rate limiting, structured logging, backups and HTTPS.

