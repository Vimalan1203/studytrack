import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import List, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import ai_service, algorithms, config, crud, schemas
from .database import Base, SessionLocal, engine, get_db
from .seed_data import seed_if_empty

logging.basicConfig(level=logging.INFO, format="%(levelname)s [%(name)s] %(message)s")
logger = logging.getLogger("studytrack")

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

ALLOWED_ORIGINS = [
    "http://localhost:5500",
    "http://127.0.0.1:5500",
    "http://localhost:8000",
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if seed_if_empty(db):
            logger.info("[startup] Seeded StudyTrack roster with 8 students and 6 enrollments.")
        else:
            logger.info("[startup] Existing roster found - skipping seed.")
    finally:
        db.close()

    if ai_service.active_mode() == "real":
        logger.info(f"[startup] AI assistant: real mode (Gemini {config.GEMINI_CHAT_MODEL}).")
    elif config.AI_MODE == "real":
        logger.info("[startup] AI assistant: AI_MODE=real but GEMINI_API_KEY is empty - using mock mode.")
    else:
        logger.info("[startup] AI assistant: mock mode (offline, no API key needed).")
    yield


app = FastAPI(title="StudyTrack", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------------------------------
# Part 2 - algorithms engine. Declared before /students/{student_id} so the
# literal paths are not captured by the path parameter.
# --------------------------------------------------------------------------
@app.get("/students/sorted", response_model=List[schemas.StudentRead], tags=["algorithms"])
def students_sorted(
    by: str = Query("age", pattern="^(age|name)$"),
    db: Session = Depends(get_db),
):
    students = crud.students_as_dicts(db)
    algorithms.insertion_sort_by_field(students, by)
    return students


@app.get("/students/search", response_model=schemas.StudentRead, tags=["algorithms"])
def students_search(name: str, db: Session = Depends(get_db)):
    students = crud.students_as_dicts(db)
    by_name = sorted(students, key=lambda student: student["name"].casefold())
    result = algorithms.binary_search_by_name(by_name, name)
    if result == -1:
        raise HTTPException(status_code=404, detail=f"No student named '{name}'")
    return result


@app.get("/students/report", response_model=schemas.ReportRead, tags=["algorithms"])
def students_report(min_age: int = 21, db: Session = Depends(get_db)):
    students = crud.students_as_dicts(db)
    return {
        "report": algorithms.format_roster_report(students),
        "count_meeting_min_age": algorithms.count_students_meeting_min_age(
            students, min_age
        ),
    }


# --------------------------------------------------------------------------
# Part 1 - Student CRUD
# --------------------------------------------------------------------------
@app.post(
    "/students/",
    response_model=schemas.StudentRead,
    status_code=status.HTTP_201_CREATED,
    tags=["students"],
)
def create_student(payload: schemas.StudentCreate, db: Session = Depends(get_db)):
    try:
        return crud.create_student(db, payload)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409, detail=f"A student with email '{payload.email}' already exists"
        )


@app.get("/students/", response_model=List[schemas.StudentRead], tags=["students"])
def list_students(min_age: Optional[int] = None, db: Session = Depends(get_db)):
    return crud.get_students(db, min_age=min_age)


@app.get("/students/{student_id}", response_model=schemas.StudentWithCourses, tags=["students"])
def read_student(student_id: int, db: Session = Depends(get_db)):
    student = crud.get_student(db, student_id)
    if student is None:
        raise HTTPException(status_code=404, detail=f"Student {student_id} not found")
    return student


@app.get(
    "/students/{student_id}/course-count",
    response_model=schemas.CourseCountRead,
    tags=["students"],
)
def student_course_count(student_id: int, db: Session = Depends(get_db)):
    if crud.get_student(db, student_id) is None:
        raise HTTPException(status_code=404, detail=f"Student {student_id} not found")
    return {
        "student_id": student_id,
        "course_count": crud.count_courses_for_student(db, student_id),
    }


@app.patch("/students/{student_id}", response_model=schemas.StudentRead, tags=["students"])
def patch_student(
    student_id: int, payload: schemas.StudentUpdate, db: Session = Depends(get_db)
):
    student = crud.get_student(db, student_id)
    if student is None:
        raise HTTPException(status_code=404, detail=f"Student {student_id} not found")
    try:
        return crud.update_student(db, student, payload)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="That email is already taken")


@app.delete("/students/{student_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["students"])
def remove_student(student_id: int, db: Session = Depends(get_db)):
    student = crud.get_student(db, student_id)
    if student is None:
        raise HTTPException(status_code=404, detail=f"Student {student_id} not found")
    crud.delete_student(db, student)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --------------------------------------------------------------------------
# Part 1 - Course CRUD
# --------------------------------------------------------------------------
@app.post(
    "/courses/",
    response_model=schemas.CourseRead,
    status_code=status.HTTP_201_CREATED,
    tags=["courses"],
)
def create_course(payload: schemas.CourseCreate, db: Session = Depends(get_db)):
    if crud.get_student(db, payload.student_id) is None:
        raise HTTPException(
            status_code=404, detail=f"Student {payload.student_id} not found"
        )
    try:
        return crud.create_course(db, payload)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Course violates a database constraint")


@app.get("/courses/", response_model=List[schemas.CourseRead], tags=["courses"])
def list_courses(db: Session = Depends(get_db)):
    return crud.get_courses(db)


@app.get("/courses/{course_id}", response_model=schemas.CourseRead, tags=["courses"])
def read_course(course_id: int, db: Session = Depends(get_db)):
    course = crud.get_course(db, course_id)
    if course is None:
        raise HTTPException(status_code=404, detail=f"Course {course_id} not found")
    return course


@app.patch("/courses/{course_id}", response_model=schemas.CourseRead, tags=["courses"])
def patch_course(
    course_id: int, payload: schemas.CourseUpdate, db: Session = Depends(get_db)
):
    course = crud.get_course(db, course_id)
    if course is None:
        raise HTTPException(status_code=404, detail=f"Course {course_id} not found")
    if payload.student_id is not None and crud.get_student(db, payload.student_id) is None:
        raise HTTPException(
            status_code=404, detail=f"Student {payload.student_id} not found"
        )
    try:
        return crud.update_course(db, course, payload)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Course violates a database constraint")


@app.delete("/courses/{course_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["courses"])
def remove_course(course_id: int, db: Session = Depends(get_db)):
    course = crud.get_course(db, course_id)
    if course is None:
        raise HTTPException(status_code=404, detail=f"Course {course_id} not found")
    crud.delete_course(db, course)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --------------------------------------------------------------------------
# Part 3 - AI assistant
# --------------------------------------------------------------------------
@app.get("/assistant/mode", response_model=schemas.AssistantMode, tags=["assistant"])
def assistant_mode():
    """Which backend the assistant is using. Never exposes the API key itself."""
    if ai_service.active_mode() == "real":
        return {
            "mode": "real",
            "chat_model": config.GEMINI_CHAT_MODEL,
            "embed_model": config.GEMINI_EMBED_MODEL,
        }
    return {"mode": "mock"}


@app.post("/assistant/summarize", response_model=schemas.SummarizeResponse, tags=["assistant"])
def assistant_summarize(payload: schemas.SummarizeRequest):
    return ai_service.summarize_notes(payload.text)


@app.get("/assistant/search", response_model=List[schemas.NoteScore], tags=["assistant"])
def assistant_search(query: str = ""):
    return ai_service.search_notes(query)


# Static mount stays last so it never shadows an API route.
app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="static")
