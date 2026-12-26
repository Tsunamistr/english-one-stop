from __future__ import annotations

import sqlite3

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException

from ..database import get_db
from ..schemas import SubjectiveAnswerSave, SubjectiveRegradeRequest
from ..services import paper_exam, subjective

router = APIRouter(prefix="/paper-exams", tags=["paper-exams"])


def _http_error(error: Exception) -> HTTPException:
    if isinstance(error, LookupError):
        return HTTPException(404, str(error))
    return HTTPException(400, str(error))


@router.get("/sessions/{session_id}")
def read_paper_exam(session_id: int, connection: sqlite3.Connection = Depends(get_db)) -> dict:
    try:
        return paper_exam.get_paper_exam(connection, session_id)
    except (ValueError, LookupError) as error:
        raise _http_error(error) from error


@router.put("/sessions/{session_id}/subjective/{question_id}")
def save_subjective_answer(
    session_id: int,
    question_id: int,
    request: SubjectiveAnswerSave,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict:
    try:
        return paper_exam.save_subjective_answer(connection, session_id, question_id, request.answer)
    except (ValueError, LookupError) as error:
        raise _http_error(error) from error


@router.post("/sessions/{session_id}/subjective/{question_id}/submit")
def submit_subjective_answer(
    session_id: int,
    question_id: int,
    request: SubjectiveAnswerSave,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict:
    try:
        return paper_exam.submit_subjective_answer(connection, session_id, question_id, request.answer)
    except (ValueError, LookupError) as error:
        raise _http_error(error) from error


@router.post("/sessions/{session_id}/submit")
def submit_paper_exam(
    session_id: int,
    request: SubjectiveRegradeRequest,
    background_tasks: BackgroundTasks,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict:
    try:
        result = paper_exam.submit_paper_exam(
            connection, session_id, profile_id=request.profile_id, model_id=request.model_id
        )
    except paper_exam.PaperExamIncompleteError as error:
        raise HTTPException(409, {"code": "incomplete_submission", **error.detail}) from error
    except (ValueError, LookupError) as error:
        raise _http_error(error) from error
    for attempt_id in result.get("grade_attempt_ids") or []:
        background_tasks.add_task(subjective.grade_attempt_task, int(attempt_id))
    return paper_exam.get_paper_exam(connection, session_id)
