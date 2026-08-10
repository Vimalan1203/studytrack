from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StudentBase(BaseModel):
    name: str = Field(min_length=1)
    email: str
    age: int = Field(gt=0)

    @field_validator("email")
    @classmethod
    def email_must_contain_at(cls, value: str) -> str:
        if "@" not in value:
            raise ValueError("email must contain an '@' character")
        return value


class StudentCreate(StudentBase):
    pass


class StudentUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1)
    email: Optional[str] = None
    age: Optional[int] = Field(default=None, gt=0)

    @field_validator("email")
    @classmethod
    def email_must_contain_at(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and "@" not in value:
            raise ValueError("email must contain an '@' character")
        return value


class CourseBase(BaseModel):
    course_name: str = Field(min_length=1)
    credits: int = Field(ge=1, le=6)
    student_id: int


class CourseCreate(CourseBase):
    pass


class CourseUpdate(BaseModel):
    course_name: Optional[str] = Field(default=None, min_length=1)
    credits: Optional[int] = Field(default=None, ge=1, le=6)
    student_id: Optional[int] = None


class CourseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    course_name: str
    credits: int
    student_id: int


class StudentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    age: int


class StudentWithCourses(StudentRead):
    courses: List[CourseRead] = []


class CourseCountRead(BaseModel):
    student_id: int
    course_count: int


class ReportRead(BaseModel):
    report: str
    count_meeting_min_age: int


class SummarizeRequest(BaseModel):
    text: str


class SummarizeResponse(BaseModel):
    topic: str
    key_points: List[str]
    difficulty: str


class NoteScore(BaseModel):
    id: int
    text: str
    score: float


class AssistantMode(BaseModel):
    mode: str
    chat_model: Optional[str] = None
    embed_model: Optional[str] = None
