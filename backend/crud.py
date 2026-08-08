from typing import List, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from . import models, schemas


def create_student(db: Session, payload: schemas.StudentCreate) -> models.Student:
    student = models.Student(**payload.model_dump())
    db.add(student)
    db.commit()
    db.refresh(student)
    return student


def get_students(db: Session, min_age: Optional[int] = None) -> List[models.Student]:
    query = db.query(models.Student)
    if min_age is not None:
        query = query.filter(models.Student.age >= min_age)
    return query.order_by(models.Student.id).all()


def get_student(db: Session, student_id: int) -> Optional[models.Student]:
    return db.query(models.Student).filter(models.Student.id == student_id).first()


def get_student_by_email(db: Session, email: str) -> Optional[models.Student]:
    return db.query(models.Student).filter(models.Student.email == email).first()


def update_student(
    db: Session, student: models.Student, payload: schemas.StudentUpdate
) -> models.Student:
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(student, field, value)
    db.commit()
    db.refresh(student)
    return student


def delete_student(db: Session, student: models.Student) -> None:
    db.delete(student)
    db.commit()


def count_courses_for_student(db: Session, student_id: int) -> int:
    return (
        db.query(func.count(models.Course.id))
        .filter(models.Course.student_id == student_id)
        .scalar()
    )


def create_course(db: Session, payload: schemas.CourseCreate) -> models.Course:
    course = models.Course(**payload.model_dump())
    db.add(course)
    db.commit()
    db.refresh(course)
    return course


def get_courses(db: Session) -> List[models.Course]:
    return db.query(models.Course).order_by(models.Course.id).all()


def get_course(db: Session, course_id: int) -> Optional[models.Course]:
    return db.query(models.Course).filter(models.Course.id == course_id).first()


def update_course(
    db: Session, course: models.Course, payload: schemas.CourseUpdate
) -> models.Course:
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(course, field, value)
    db.commit()
    db.refresh(course)
    return course


def delete_course(db: Session, course: models.Course) -> None:
    db.delete(course)
    db.commit()


def students_as_dicts(db: Session) -> List[dict]:
    return [
        {"id": s.id, "name": s.name, "email": s.email, "age": s.age}
        for s in get_students(db)
    ]
