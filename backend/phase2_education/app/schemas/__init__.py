"""Request schemas (validated input) and AI-output schemas (validated model replies)."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from vidya_shared.schemas_common import AIMeta  # noqa: F401  (re-exported for the education code)

Difficulty = Literal["easy", "medium", "hard"]
ShortStr = Field(min_length=1, max_length=200)


# ---------- shared ----------
class LearningContext(BaseModel):
    grade: int = Field(ge=1, le=16, description="Class/grade 1-12 (13-16 reserved for future college levels)")
    subject: str = Field(min_length=1, max_length=120)
    chapter: Optional[str] = Field(default=None, max_length=200)
    topic: str = Field(min_length=1, max_length=200)
    language: str = Field(min_length=2, max_length=8, description="Language code from the registry")
    difficulty: Difficulty = "medium"
    instructions: Optional[str] = Field(default=None, max_length=1500)
    allow_untested: bool = False

    @field_validator("subject", "topic", "chapter", "instructions")
    @classmethod
    def strip(cls, v):
        return v.strip() if isinstance(v, str) else v

    @model_validator(mode="after")
    def non_empty(self):
        if not self.subject or not self.topic:
            raise ValueError("Subject and topic must not be blank")
        return self


# ---------- lesson ----------
class LessonSection(BaseModel):
    heading: str
    explanation: str


class Example(BaseModel):
    title: str
    explanation: str


class VocabItem(BaseModel):
    term: str
    meaning: str


class QA(BaseModel):
    question: str
    answer: str


class LessonContent(BaseModel):
    title: str
    learning_objectives: list[str] = Field(min_length=1, max_length=6)
    introduction: str
    sections: list[LessonSection] = Field(min_length=1, max_length=8)
    examples: list[Example] = Field(min_length=1, max_length=6)
    key_vocabulary: list[VocabItem] = Field(default_factory=list, max_length=12)
    summary: str
    revision_questions: list[QA] = Field(default_factory=list, max_length=8)
    teacher_notes: Optional[str] = None


class LessonRequest(LearningContext):
    secondary_language: Optional[str] = Field(default=None, description="Second language for a bilingual lesson")
    length: Literal["short", "standard", "detailed"] = "standard"


class LessonRefineRequest(BaseModel):
    lesson: LessonContent
    instruction: str = Field(min_length=3, max_length=1500)
    context: LessonRequest


class TranslateLessonRequest(BaseModel):
    lesson: LessonContent
    target_language: str
    grade: int = Field(ge=1, le=16)
    allow_untested: bool = False


# ---------- worksheet ----------
QuestionType = Literal["mcq", "fill_blank", "true_false", "short_answer", "long_answer"]


class WorksheetQuestion(BaseModel):
    type: QuestionType
    question: str
    options: Optional[list[str]] = None
    answer: str
    explanation: str = ""

    @model_validator(mode="after")
    def check_options(self):
        if not self.question.strip():
            raise ValueError("Question text must not be empty")
        if self.type == "mcq":
            if not self.options or len(self.options) < 3:
                raise ValueError("MCQ questions need at least 3 options")
            cleaned = [o.strip() for o in self.options]
            if any(not o for o in cleaned) or len({o.casefold() for o in cleaned}) != len(cleaned):
                raise ValueError("MCQ options must be non-empty and all different")
            if self.answer.strip() not in cleaned:
                raise ValueError("MCQ answer must exactly match one of the options")
        if self.type == "true_false":
            ans = self.answer.strip().rstrip(".").casefold()
            if ans not in ("true", "false"):
                raise ValueError("A true/false answer must be exactly True or False")
            self.answer = "True" if ans == "true" else "False"
            self.options = ["True", "False"]
        return self


class WorksheetContent(BaseModel):
    title: str
    instructions: str
    questions: list[WorksheetQuestion] = Field(min_length=1, max_length=40)


class WorksheetRequest(LearningContext):
    num_questions: int = Field(default=10, ge=1, le=30)
    question_types: list[QuestionType] = Field(default_factory=lambda: ["mcq", "fill_blank", "short_answer"], min_length=1)
    include_answer_key: bool = True


# ---------- quiz ----------
class QuizQuestion(BaseModel):
    question: str = Field(min_length=1)
    options: list[str] = Field(min_length=4, max_length=4)
    correct_index: int = Field(ge=0, le=3)
    explanation: str
    concept: str = Field(default="", description="Short name of the concept tested")

    @model_validator(mode="after")
    def distinct_options(self):
        cleaned = [o.strip() for o in self.options]
        if any(not o for o in cleaned) or len({o.casefold() for o in cleaned}) != 4:
            raise ValueError("The 4 options must be non-empty and all different")
        return self


class QuizContent(BaseModel):
    title: str
    questions: list[QuizQuestion] = Field(min_length=1, max_length=20)


class QuizRequest(LearningContext):
    num_questions: int = Field(default=5, ge=1, le=15)
    focus_concepts: list[str] = Field(default_factory=list, max_length=10,
                                      description="Concepts the student got wrong last time")


# ---------- flashcards ----------
class Flashcard(BaseModel):
    front: str
    back: str
    hint: Optional[str] = None


class FlashcardSet(BaseModel):
    title: str
    cards: list[Flashcard] = Field(min_length=1, max_length=40)


class FlashcardRequest(LearningContext):
    num_cards: int = Field(default=10, ge=1, le=30)
    source_text: Optional[str] = Field(default=None, max_length=20000,
                                       description="Optional lesson/notes text to build cards from")


# ---------- assistant ----------
class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=8000)


class AssistantRequest(BaseModel):
    messages: list[ChatTurn] = Field(min_length=1, max_length=30)
    grade: int = Field(ge=1, le=16)
    subject: Optional[str] = Field(default=None, max_length=120)
    language: str
    allow_untested: bool = False

    @model_validator(mode="after")
    def last_is_user(self):
        if self.messages[-1].role != "user":
            raise ValueError("The last message must be from the user")
        return self


# ---------- summarizer ----------
SummaryFormat = Literal["short", "detailed", "key_points", "definitions", "revision_notes"]


class SummarizeTextRequest(BaseModel):
    text: str = Field(min_length=1, max_length=600_000)
    format: SummaryFormat = "short"
    output_language: str = "en"
    grade: int = Field(default=8, ge=1, le=16)
    allow_untested: bool = False


class ContentTranslateRequest(BaseModel):
    """Same JSON shape as before (kind, content, target_language, grade, allow_untested), now validated."""
    kind: Literal["lesson", "worksheet", "flashcards", "quiz"]
    content: dict
    target_language: str = Field(min_length=2, max_length=8)
    grade: int = Field(default=8, ge=1, le=16)
    allow_untested: bool = False


class ExportRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    markdown: str = Field(min_length=1, max_length=400000)
