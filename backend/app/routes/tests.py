from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.classroom import Classroom
from app.models.subject import Subject
from app.models.test import Test
from app.schemas.test import TestCreate, TestResponse, TestUpdateStatus
from app.schemas.common import MessageResponse
from app.utils.security import require_teacher
from app.models.question import Question
from fastapi.responses import FileResponse

from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
)

from reportlab.lib.styles import getSampleStyleSheet

import tempfile
import os

from app.models.question_option import QuestionOption
from app.models.result import Result

router = APIRouter(prefix="/tests", tags=["Testet"])


@router.post("/", response_model=TestResponse, status_code=201)
def create_test(
    test_data: TestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    classroom = db.query(Classroom).filter(
        Classroom.id == test_data.classroom_id,
        Classroom.teacher_id == current_user.id,
    ).first()

    if not classroom:
        raise HTTPException(status_code=404, detail="Klasa nuk u gjet")

    subject = db.query(Subject).filter(
        Subject.id == test_data.subject_id,
        Subject.classroom_id == test_data.classroom_id,
    ).first()

    if not subject:
        raise HTTPException(status_code=404, detail="Lenda nuk u gjet ne kete klase")

    new_test = Test(
        title=test_data.title,
        classroom_id=test_data.classroom_id,
        subject_id=test_data.subject_id,
    )

    db.add(new_test)
    db.commit()
    db.refresh(new_test)

    return new_test


@router.get("/", response_model=list[TestResponse])
def get_my_tests(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    tests = db.query(Test).join(Classroom).filter(
        Classroom.teacher_id == current_user.id,
        Test.status != "archived",
    ).all()

    return tests


@router.get("/archived", response_model=list[TestResponse])
def get_my_archived_tests(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    return db.query(Test).join(Classroom).filter(
        Classroom.teacher_id == current_user.id,
        Test.status == "archived",
    ).all()


@router.get("/classroom/{classroom_id}", response_model=list[TestResponse])
def get_tests_by_classroom(
    classroom_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    classroom = db.query(Classroom).filter(
        Classroom.id == classroom_id,
        Classroom.teacher_id == current_user.id,
    ).first()

    if not classroom:
        raise HTTPException(status_code=404, detail="Klasa nuk u gjet")

    return db.query(Test).filter(
        Test.classroom_id == classroom_id,
        Test.status != "archived",
    ).all()


@router.get("/subject/{subject_id}", response_model=list[TestResponse])
def get_tests_by_subject(
    subject_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    subject = db.query(Subject).join(Classroom).filter(
        Subject.id == subject_id,
        Classroom.teacher_id == current_user.id,
    ).first()

    if not subject:
        raise HTTPException(status_code=404, detail="Lenda nuk u gjet")

    return db.query(Test).filter(
        Test.subject_id == subject_id,
        Test.status != "archived",
    ).all()


@router.get("/{test_id}", response_model=TestResponse)
def get_test(
    test_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    test = (
        db.query(Test)
        .join(Classroom)
        .filter(
            Test.id == test_id,
            Classroom.teacher_id == current_user.id,
        )
        .first()
    )

    if not test:
        raise HTTPException(status_code=404, detail="Testi nuk u gjet")

    return test


@router.put("/{test_id}/status", response_model=TestResponse)
def update_test_status(
    test_id: int,
    status_data: TestUpdateStatus,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    test = (
        db.query(Test)
        .join(Classroom)
        .filter(
            Test.id == test_id,
            Classroom.teacher_id == current_user.id,
        )
        .first()
    )

    if not test:
        raise HTTPException(status_code=404, detail="Testi nuk u gjet")

    test.status = status_data.status

    db.commit()
    db.refresh(test)

    return test



@router.get("/{test_id}/pdf")
def download_test_pdf(
    test_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    test = (
        db.query(Test)
        .join(Classroom)
        .filter(
            Test.id == test_id,
            Classroom.teacher_id == current_user.id,
        )
        .first()
    )

    if not test:
        raise HTTPException(
            status_code=404,
            detail="Testi nuk u gjet"
        )

    questions = (
        db.query(Question)
        .filter(Question.test_id == test.id)
        .order_by(Question.id)
        .all()
    )

    options_by_question: dict[int, list[QuestionOption]] = {}
    if questions:
        all_options = (
            db.query(QuestionOption)
            .filter(QuestionOption.question_id.in_([q.id for q in questions]))
            .all()
        )
        for option in all_options:
            options_by_question.setdefault(option.question_id, []).append(option)

    temp_file = tempfile.NamedTemporaryFile(
        delete=False,
        suffix=".pdf"
    )

    doc = SimpleDocTemplate(temp_file.name)

    styles = getSampleStyleSheet()

    content = []

    content.append(
        Paragraph(
            f"<b>{test.title}</b>",
            styles["Title"]
        )
    )

    content.append(Spacer(1, 12))

    content.append(
        Paragraph(
            "Emri dhe Mbiemri: ______________________________",
            styles["Normal"]
        )
    )

    content.append(
        Paragraph(
            "Data: ______________________________",
            styles["Normal"]
        )
    )

    content.append(Spacer(1, 20))

    for index, question in enumerate(questions, start=1):

        content.append(
            Paragraph(
                f"{index}. {question.question_text}",
                styles["Heading4"]
            )
        )

        options = options_by_question.get(question.id, [])

        if options:

            letters = ["A", "B", "C", "D"]

            for i, option in enumerate(options):

                content.append(
                    Paragraph(
                        f"{letters[i]}) {option.option_text}",
                        styles["Normal"]
                    )
                )

        else:

            content.append(
                Paragraph(
                    "________________________________________",
                    styles["Normal"]
                )
            )

            content.append(
                Paragraph(
                    "________________________________________",
                    styles["Normal"]
                )
            )

        content.append(Spacer(1, 10))

    doc.build(content)

    background_tasks.add_task(os.remove, temp_file.name)

    return FileResponse(
        temp_file.name,
        media_type="application/pdf",
        filename=f"{test.title}.pdf"
    )




@router.delete("/{test_id}", response_model=MessageResponse)
def delete_test(
    test_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    test = db.query(Test).join(Classroom).filter(
        Test.id == test_id,
        Classroom.teacher_id == current_user.id,
    ).first()

    if not test:
        raise HTTPException(status_code=404, detail="Testi nuk u gjet")

    has_results = (
        db.query(Result)
        .join(Question, Result.question_id == Question.id)
        .filter(Question.test_id == test.id)
        .first()
    )

    if has_results:
        test.status = "archived"
        db.commit()
        return {"message": "Testi ka rezultate te lidhura, u arkivua (jo i fshire)"}

    has_questions = db.query(Question).filter(Question.test_id == test.id).first()

    if has_questions:
        raise HTTPException(
            status_code=400,
            detail="Testi nuk mund te fshihet sepse ka pyetje"
        )

    db.delete(test)
    db.commit()

    return {"message": "Testi u fshi me sukses"}
