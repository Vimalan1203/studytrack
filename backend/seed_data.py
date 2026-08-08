from sqlalchemy.orm import Session

from . import models

SEED_STUDENTS = [
    {"name": "Aditi Rao",     "email": "aditi.rao@example.com",     "age": 22},
    {"name": "Rohan Mehta",   "email": "rohan.mehta@example.com",   "age": 19},
    {"name": "Kavya Nair",    "email": "kavya.nair@example.com",    "age": 25},
    {"name": "Farhan Sheikh", "email": "farhan.sheikh@example.com", "age": 18},
    {"name": "Priya Iyer",    "email": "priya.iyer@example.com",    "age": 21},
    {"name": "Devansh Gupta", "email": "devansh.gupta@example.com", "age": 23},
    {"name": "Meera Joshi",   "email": "meera.joshi@example.com",   "age": 20},
    {"name": "Sameer Khan",   "email": "sameer.khan@example.com",   "age": 24},
]

# Enrollments keyed by seeded student email. Aditi Rao has 3 so
# GET /students/{id}/course-count has a multi-course case to demonstrate.
SEED_COURSES = [
    {"email": "aditi.rao@example.com", "course_name": "Data Structures", "credits": 4},
    {"email": "aditi.rao@example.com", "course_name": "Databases", "credits": 3},
    {"email": "aditi.rao@example.com", "course_name": "Web Development", "credits": 2},
    {"email": "rohan.mehta@example.com", "course_name": "Data Structures", "credits": 4},
    {"email": "kavya.nair@example.com", "course_name": "Machine Learning", "credits": 5},
    {"email": "kavya.nair@example.com", "course_name": "Databases", "credits": 3},
]


def seed_if_empty(db: Session) -> bool:
    """Insert the seed roster only when the Student table is empty."""
    if db.query(models.Student).first() is not None:
        return False

    students_by_email = {}
    for row in SEED_STUDENTS:
        student = models.Student(**row)
        db.add(student)
        students_by_email[row["email"]] = student
    db.flush()

    for row in SEED_COURSES:
        owner = students_by_email[row["email"]]
        db.add(
            models.Course(
                course_name=row["course_name"],
                credits=row["credits"],
                student_id=owner.id,
            )
        )

    db.commit()
    return True
