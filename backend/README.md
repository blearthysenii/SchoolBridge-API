# SchoolBridge API

SchoolBridge API powers a teacher-focused platform for managing classes, students, subjects, topics, tests, online test sessions, AI grading, and learning-gap analytics.

## Tech Stack

- Python 3.14
- FastAPI
- SQLAlchemy
- Alembic
- PostgreSQL/Neon in production
- JWT authentication with optional 7-day "Remember Me" sessions
- Google OAuth verification
- OpenAI-compatible chat completions for AI grading and AI analytics
- ReportLab for printable PDF tests and AI report exports

## Features

- Teacher registration, email verification, login, Google login, forgot/reset password
- Classrooms with school-year period fields
- Students with optional parent phone and final grade
- Subjects and topics
- Test builder with multiple choice, true/false, short answer, and essay questions
- Printable PDF tests
- Online test sessions with public student join flow
- Autosaved online answers
- Automatic grading for objective questions
- AI grading for short answer and essay responses
- Teacher review and override for AI grades
- Student, classroom, test, dashboard, and topic analytics
- Demo seed data for diploma presentation

## AI Grading

Online submissions are graded before finalization whenever possible. Objective questions use deterministic answer matching. Short-answer and essay questions call the configured OpenAI API and include grade level, classroom, subject, topic, question, student answer, expected answer, and max points in the grading context.

If OpenAI fails or times out, the submission still succeeds. Text answers are saved with `needs_teacher_review = true`, `graded_by = "system"`, and teacher-facing feedback explaining that review is required.

## AI Analytics

Teachers can generate an AI analysis for an online test session after students submit. The analysis is stored in `ai_session_analyses` and can be exported as a PDF from:

```text
GET /test-sessions/{session_id}/ai-analysis/pdf
```

## Online Test Sessions

Students do not need accounts. They join with a session code and student code, answer questions, and submit. Draft answers are autosaved through:

```text
PATCH /online-tests/attempt/{attempt_id}/answers
```

Final submission runs grading, syncs online answers into the shared `results` table when an answer is fully graded, and recalculates analytics through the shared student statistics service.

## Database Setup

Set `DATABASE_URL` to your PostgreSQL/Neon connection string.

Run migrations:

```bash
alembic upgrade head
```

`AUTO_CREATE_TABLES` defaults to `false` for safer production deployments. Only set it to `true` for throwaway local development databases.

## Alembic Migrations

Common commands:

```bash
alembic heads
alembic current
alembic upgrade head
alembic revision --autogenerate -m "describe change"
```

## Environment Variables

```env
SECRET_KEY=replace-with-a-long-random-secret
DATABASE_URL=postgresql://...
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
REMEMBER_ME_ACCESS_TOKEN_EXPIRE_DAYS=7
GOOGLE_CLIENT_ID=...
OPENAI_API_KEY=...
AI_MODEL=gpt-4o-mini
CORS_ORIGINS=http://localhost:5173
AUTO_CREATE_TABLES=false
RESEND_API_KEY=
RESEND_FROM_EMAIL=
```

## Run Locally

```bash
cd backend
python -m pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

API health:

```text
GET /health
```

## API Docs

FastAPI documentation is available while the server is running:

- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## Tests

```bash
python -m pytest
```

The tests use SQLite in memory and do not touch local or production databases.

## Demo Seed Data

After migrations, run:

```bash
python scripts/seed_demo_data.py
```

Demo login:

```text
Email: demo@schoolbridge.local
Password: Demo12345!
Online session code: DEMO24
```

## Deployment Notes

- Use PostgreSQL/Neon and run `alembic upgrade head` before starting the service.
- Set `AUTO_CREATE_TABLES=false` in production.
- Configure the frontend origin in `CORS_ORIGINS`.
- Use a strong `SECRET_KEY`.
- Keep `OPENAI_API_KEY`, `GOOGLE_CLIENT_ID`, and email provider keys in secure environment variables.
- Start command:

```bash
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```
