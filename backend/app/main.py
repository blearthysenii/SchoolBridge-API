from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.database import Base, engine

from app.models.user import User
from app.models.classroom import Classroom
from app.models.student import Student
from app.models.subject import Subject
from app.models.concept import Concept
from app.models.test import Test
from app.models.question import Question
from app.models.result import Result
from app.models.question_option import QuestionOption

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


@app.get("/")
def home():
    return {"message": "SchoolBridge API is running"}


@app.api_route("/health", methods=["GET", "HEAD"])
async def health(request: Request):
    if request.method == "HEAD":
        return Response(status_code=200)
    return {"status": "ok"}