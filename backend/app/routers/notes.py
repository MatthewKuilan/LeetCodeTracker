from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Note, Problem, User
from app.observability import logger
from app.schemas.notes import NoteCreate, NoteResponse, NoteUpdate
from app.services.auth import get_current_user

router = APIRouter()


@router.get(
    "/api/problems/{problem_id}/notes",
    response_model=NoteResponse | None,
)
def get_notes(
    problem_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Note | None:
    problem = db.scalar(select(Problem).where(Problem.id == problem_id))

    if problem is None:
        raise HTTPException(status_code=404, detail="Problem not found")

    note = db.scalar(
        select(Note).where(
            Note.problem_id == problem_id,
            Note.user_id == current_user.id,
        )
    )

    return note


# needs to verify the problem exists
@router.post("/api/problems/{problem_id}/notes", response_model=NoteResponse, status_code=201)
def create_problem_note(
    problem_id: int,
    note_data: NoteCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    problem = db.scalar(select(Problem).where(Problem.id == problem_id))

    if problem is None:
        raise HTTPException(status_code=404, detail="Problem not found")

    existing_note = db.scalar(
        select(Note).where(
            Note.problem_id == problem_id,
            Note.user_id == current_user.id,
        )
    )
    if existing_note is not None:
        raise HTTPException(status_code=409, detail="A note already exists for this problem")

    note = Note(
        content=note_data.content,
        user_id=current_user.id,
        problem_id=problem_id,
    )
    db.add(note)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A note already exists for this problem",
        ) from exc
    db.refresh(note)

    return note


@router.put("/api/problems/{problem_id}/notes", response_model=NoteResponse)
def update_problem_note(
    problem_id: int,
    note_content: NoteUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    problem = db.scalar(select(Problem).where(Problem.id == problem_id))

    if problem is None:
        raise HTTPException(status_code=404, detail="Problem does not exist")

    note = db.scalar(
        select(Note).where(Note.problem_id == problem_id, Note.user_id == current_user.id)
    )

    if note is None:
        raise HTTPException(status_code=404, detail="Note does not exist")

    if "content" in note_content.model_dump():
        note.content = note_content.content

    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("database_error", extra={"error_type": type(exc).__name__})
        raise HTTPException(status_code=500, detail="Internal server error") from exc
    db.refresh(note)

    return note


# needs to verify the problem exists
@router.delete(
    "/api/problems/{problem_id}/notes",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_problem_note(
    problem_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    problem = db.scalar(select(Problem).where(Problem.id == problem_id))

    if problem is None:
        raise HTTPException(status_code=404, detail="Problem does not exist")

    note = db.scalar(
        select(Note).where(
            Note.problem_id == problem_id,
            Note.user_id == current_user.id,
        )
    )
    if note is None:
        raise HTTPException(status_code=404, detail="Note not found")

    db.delete(note)
    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("database_error", extra={"error_type": type(exc).__name__})
        raise HTTPException(status_code=500, detail="Internal server error") from exc

    return Response(status_code=status.HTTP_204_NO_CONTENT)
