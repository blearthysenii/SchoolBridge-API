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
    HRFlowable,
    KeepTogether,
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from xml.sax.saxutils import escape

import tempfile
import os

from app.models.question_option import QuestionOption
from app.models.result import Result
from app.models.test_session import TestSession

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
            .order_by(QuestionOption.question_id, QuestionOption.id)
            .all()
        )
        for option in all_options:
            options_by_question.setdefault(option.question_id, []).append(option)

    temp_file = tempfile.NamedTemporaryFile(
        delete=False,
        suffix=".pdf"
    )

    doc = SimpleDocTemplate(
        temp_file.name,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
    )

    styles = getSampleStyleSheet()
    page_width = A4[0] - doc.leftMargin - doc.rightMargin
    total_points = sum(question.points for question in questions)

    title_style = ParagraphStyle(
        "TestTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=16,
        leading=20,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#111827"),
        spaceAfter=10,
    )
    field_style = ParagraphStyle(
        "TestField",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#1F2937"),
    )
    question_style = ParagraphStyle(
        "QuestionText",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10.5,
        leading=15,
        alignment=TA_LEFT,
        textColor=colors.HexColor("#111827"),
        spaceAfter=8,
    )
    option_style = ParagraphStyle(
        "OptionText",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#1F2937"),
    )
    def draw_footer(canvas, document):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#E5E7EB"))
        canvas.setLineWidth(0.4)
        canvas.line(
            document.leftMargin,
            13 * mm,
            A4[0] - document.rightMargin,
            13 * mm,
        )
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#6B7280"))
        canvas.drawRightString(
            A4[0] - document.rightMargin,
            8 * mm,
            f"Faqe {document.page}",
        )
        canvas.restoreState()

    content = [
        Paragraph(f"<b>{escape(test.title)}</b>", title_style),
        Spacer(1, 7 * mm),
    ]

    header_fields = Table(
        [
            [
                Paragraph("Emri: ________________________________", field_style),
                Paragraph("Klasa: _______________________________", field_style),
            ],
            [
                Paragraph("Data: ________________________________", field_style),
                Paragraph(f"Pikët: __________ / {total_points}", field_style),
            ],
        ],
        colWidths=[page_width / 2, page_width / 2],
        hAlign="LEFT",
    )
    header_fields.setStyle(
        TableStyle(
            [
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    content.extend([header_fields, Spacer(1, 9 * mm)])

    for index, question in enumerate(questions, start=1):
        question_block = [
            HRFlowable(
                width="100%",
                thickness=0.45,
                color=colors.HexColor("#DADDE3"),
                spaceBefore=0,
                spaceAfter=7,
            ),
            Paragraph(
                (
                    f"<b>{index}.</b> {escape(question.question_text)} "
                    f"<font size=\"9\" color=\"#4B5563\">({question.points} pikë)</font>"
                ),
                question_style,
            ),
        ]

        options = options_by_question.get(question.id, [])

        if options:
            option_cells = []
            for option_index, option in enumerate(options):
                letter = chr(ord("A") + option_index)
                option_cells.append(
                    Paragraph(
                        f"<b>{letter}.</b> {escape(option.option_text)}",
                        option_style,
                    )
                )

            option_rows = []
            for row_index in range(0, len(option_cells), 2):
                row = option_cells[row_index:row_index + 2]
                if len(row) == 1:
                    row.append(Paragraph("", option_style))
                option_rows.append(row)

            options_table = Table(
                option_rows,
                colWidths=[page_width * 0.49, page_width * 0.49],
                hAlign="LEFT",
            )
            options_table.setStyle(
                TableStyle(
                    [
                        ("LEFTPADDING", (0, 0), (-1, -1), 0),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                        ("TOPPADDING", (0, 0), (-1, -1), 4),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ]
                )
            )
            question_block.append(options_table)
        else:
            blank_space = 28 * mm if question.question_type == "essay" else 14 * mm
            question_block.append(Spacer(1, blank_space))

        question_block.append(Spacer(1, 8 * mm))
        content.append(KeepTogether(question_block))

    doc.build(content, onFirstPage=draw_footer, onLaterPages=draw_footer)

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
    has_online_sessions = db.query(TestSession).filter(
        TestSession.test_id == test.id,
    ).first()

    if has_results or has_online_sessions:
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
