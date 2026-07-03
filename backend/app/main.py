from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.database import Base, engine

# Imported so they register on Base.metadata before create_all() / Alembic autogenerate run below.
from app.models.user import User  # noqa: F401
from app.models.classroom import Classroom  # noqa: F401
from app.models.student import Student  # noqa: F401
from app.models.subject import Subject  # noqa: F401
from app.models.concept import Concept  # noqa: F401
from app.models.test import Test  # noqa: F401
from app.models.question import Question  # noqa: F401
from app.models.result import Result  # noqa: F401
from app.models.question_option import QuestionOption  # noqa: F401
from app.models.test_session import TestSession  # noqa: F401
from app.models.student_attempt import StudentAttempt  # noqa: F401
from app.models.student_answer import StudentAnswer  # noqa: F401
from app.models.ai_session_analysis import AiSessionAnalysis  # noqa: F401

from app.routes.users import router as users_router
from app.routes.classrooms import router as classrooms_router
from app.routes.students import router as students_router
from app.routes.subjects import router as subjects_router
from app.routes.concepts import router as concepts_router
from app.routes.tests import router as tests_router
from app.routes.questions import router as questions_router
from app.routes.results import router as results_router
from app.routes.analytics import router as analytics_router
from app.routes.classroom_analytics import router as classroom_analytics_router
from app.routes.dashboard import router as dashboard_router
from app.routes.test_sessions import router as test_sessions_router
from app.routes.online_tests import router as online_tests_router


app = FastAPI(
    title="SchoolBridge API",
    description="API për platformën e analizës së boshllëqeve arsimore SchoolBridge",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if settings.AUTO_CREATE_TABLES:
    Base.metadata.create_all(bind=engine)

app.include_router(users_router)
app.include_router(classrooms_router)
app.include_router(students_router)
app.include_router(subjects_router)
app.include_router(concepts_router)
app.include_router(tests_router)
app.include_router(questions_router)
app.include_router(results_router)
app.include_router(analytics_router)
app.include_router(classroom_analytics_router)
app.include_router(dashboard_router)
app.include_router(test_sessions_router)
app.include_router(online_tests_router)


@app.get("/")
def home():
    return {"message": "API e SchoolBridge po funksionon"}


@app.api_route("/health", methods=["GET", "HEAD"])
async def health(request: Request):
    if request.method == "HEAD":
        return Response(status_code=200)
    return {"status": "ok"}
