from __future__ import annotations

import sqlite3

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import FileResponse

from ..database import get_db
from ..schemas import (
    PaperPackagePayload,
    SubjectiveChatRequest,
    SubjectiveImportRequest,
    SubjectiveQuestionCreate,
    SubjectiveQuestionUpdate,
    SubjectiveRegradeRequest,
)
from ..services import subjective

router = APIRouter(prefix="/subjective", tags=["subjective"])


def _http_error(error: Exception) -> HTTPException:
    if isinstance(error, LookupError):
        return HTTPException(404, str(error))
    return HTTPException(400, str(error))


@router.get("/questions")
def list_questions(paper_id: int | None = None, connection: sqlite3.Connection = Depends(get_db)) -> list[dict]:
    return subjective.list_questions(connection, paper_id)


@router.post("/questions")
def create_question(
    request: SubjectiveQuestionCreate,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict:
    try:
        return subjective.create_question(connection, request.model_dump())
    except (ValueError, LookupError) as error:
        raise _http_error(error) from error


@router.get("/questions/{question_id}")
def get_question(question_id: int, connection: sqlite3.Connection = Depends(get_db)) -> dict:
    try:
        return subjective.serialize_question(subjective.get_question_row(connection, question_id))
    except LookupError as error:
        raise _http_error(error) from error


@router.put("/questions/{question_id}")
def update_question(
    question_id: int,
    request: SubjectiveQuestionUpdate,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict:
    try:
        return subjective.update_question(connection, question_id, request.model_dump(exclude_unset=True))
    except (ValueError, LookupError) as error:
        raise _http_error(error) from error


@router.delete("/questions/{question_id}")
def delete_question(question_id: int, connection: sqlite3.Connection = Depends(get_db)) -> dict:
    try:
        subjective.delete_question(connection, question_id)
        return {"deleted": True}
    except (ValueError, LookupError) as error:
        raise _http_error(error) from error


@router.get("/questions/{question_id}/image")
def question_image(question_id: int, connection: sqlite3.Connection = Depends(get_db)):
    try:
        row = subjective.get_question_row(connection, question_id)
        path = subjective.image_path(row["image_filename"] or "")
    except (LookupError, FileNotFoundError) as error:
        raise HTTPException(404, "没有找到配图") from error
    return FileResponse(path, media_type=row["image_mime"] or "image/png", headers={"Cache-Control": "no-store"})


@router.get("/papers")
def bindable_papers(connection: sqlite3.Connection = Depends(get_db)) -> dict:
    return {"papers": subjective.list_bindable_papers(connection)}


@router.post("/import")
def import_items(
    request: SubjectiveImportRequest,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict:
    try:
        return subjective.import_items(connection, request.mode, request.items)
    except ValueError as error:
        raise _http_error(error) from error


@router.post("/package/validate")
def validate_package(
    request: PaperPackagePayload,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict:
    try:
        checked = subjective.validate_paper_package(
            connection, request.paper_id, request.paper, [section.model_dump() for section in request.sections]
        )
        return {key: value for key, value in checked.items() if key != "normalized"}
    except (ValueError, LookupError) as error:
        raise _http_error(error) from error


@router.post("/package/import")
def import_package(
    request: PaperPackagePayload,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict:
    try:
        return subjective.import_paper_package(
            connection, request.paper_id, request.paper, [section.model_dump() for section in request.sections]
        )
    except (ValueError, LookupError) as error:
        raise _http_error(error) from error


@router.get("/attempts/{attempt_id}")
def read_attempt(attempt_id: int, connection: sqlite3.Connection = Depends(get_db)) -> dict:
    try:
        attempt_row = subjective.get_attempt(connection, attempt_id)
        question_row = subjective.get_question_row(connection, int(attempt_row["question_id"]))
        question = subjective.serialize_question(question_row, detail=True)
        question.pop("reference_answer", None)
        question.pop("rubric", None)
        return {
            "attempt": subjective.serialize_attempt(attempt_row, include_answer_assets=True),
            "question": question,
        }
    except LookupError as error:
        raise _http_error(error) from error


@router.post("/attempts/{attempt_id}/regrade")
def regrade_attempt(
    attempt_id: int,
    request: SubjectiveRegradeRequest,
    background_tasks: BackgroundTasks,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict:
    try:
        attempt = subjective.regrade_attempt(
            connection, attempt_id, profile_id=request.profile_id, model_id=request.model_id
        )
        background_tasks.add_task(subjective.grade_attempt_task, attempt_id)
        return {"attempt": attempt}
    except (ValueError, LookupError) as error:
        raise _http_error(error) from error


@router.get("/attempts/{attempt_id}/chat")
def review_chat_history(attempt_id: int, connection: sqlite3.Connection = Depends(get_db)) -> dict:
    try:
        return subjective.review_chat_history(connection, attempt_id)
    except LookupError as error:
        raise _http_error(error) from error


@router.post("/attempts/{attempt_id}/chat")
def review_chat(
    attempt_id: int,
    request: SubjectiveChatRequest,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict:
    try:
        return subjective.review_chat(
            connection,
            attempt_id,
            request.message,
            profile_id=request.profile_id,
            model_id=request.model_id,
            attachments=request.attachments or [],
        )
    except (ValueError, LookupError) as error:
        raise _http_error(error) from error
