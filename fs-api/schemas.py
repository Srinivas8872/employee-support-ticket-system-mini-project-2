import enum
from datetime import date, datetime

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)

from models import TicketPriority, TicketStatus, UserRole

# ==========================================
# Validation Helpers
# ==========================================

def validate_clean_string(value: str, field_name: str) -> str:
    """Validate that a string is neither empty nor whitespace-only, and return stripped string."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} cannot be empty or whitespace only")
    return value.strip()


# ==========================================
# Existing Task Schemas (Preserved unchanged)
# ==========================================

class TaskCreate(BaseModel):
    title: str = Field(min_length=1)
    description: str = ""
    completed: bool = False
    project_id: int


class TaskUpdate(BaseModel):
    title: str = Field(min_length=1)
    description: str = ""
    completed: bool = False


class TaskPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1)
    description: str | None = None
    completed: bool | None = None
    due_date: date | None = None


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    completed: bool
    project_id: int
    due_date: date | None = None
    owner_id: int | None = None


# ==========================================
# User Schemas
# ==========================================

class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    role: UserRole

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        return validate_clean_string(v, "Name")


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr
    role: UserRole
    created_at: datetime


# ==========================================
# Ticket Schemas
# ==========================================

class TicketCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    category: str = Field(min_length=1, max_length=100)
    priority: TicketPriority = TicketPriority.LOW
    user_id: int | None = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: str) -> str:
        return validate_clean_string(v, "Title")

    @field_validator("category")
    @classmethod
    def validate_category(cls, v: str) -> str:
        return validate_clean_string(v, "Category")


class TicketPatch(BaseModel):
    title: str | None = None
    description: str | None = None
    category: str | None = None
    priority: TicketPriority | None = None
    status: TicketStatus | None = None

    @model_validator(mode="before")
    @classmethod
    def validate_patch_fields(cls, values: dict):
        if not isinstance(values, dict):
            return values

        # Explicitly reject explicit null for required fields if present in input
        for field in ("title", "category", "priority", "status"):
            if field in values and values[field] is None:
                raise ValueError(f"Field '{field}' cannot be null")

        # Validate string fields against empty/whitespace if provided
        if "title" in values and values["title"] is not None:
            validate_clean_string(values["title"], "Title")

        if "category" in values and values["category"] is not None:
            validate_clean_string(values["category"], "Category")

        return values


class TicketRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None
    category: str
    priority: TicketPriority
    status: TicketStatus
    user_id: int
    created_at: datetime
    updated_at: datetime
    sla_deadline: datetime
    is_overdue: bool


class PaginatedTicketsResponse(BaseModel):
    items: list[TicketRead]
    total: int
    skip: int
    limit: int


# ==========================================
# Comment Schemas
# ==========================================

class CommentCreate(BaseModel):
    message: str = Field(min_length=1)
    user_id: int | None = None

    @field_validator("message")
    @classmethod
    def validate_message(cls, v: str) -> str:
        return validate_clean_string(v, "Message")


class CommentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    message: str
    ticket_id: int
    user_id: int
    created_at: datetime


# ==========================================
# Authentication Schemas
# ==========================================

class AuthRegister(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("name")
    @classmethod
    def validate_auth_name(cls, v: str) -> str:
        return validate_clean_string(v, "Name")


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ==========================================
# Chat Schemas
# ==========================================

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)

    @field_validator("message")
    @classmethod
    def validate_chat_message(cls, v: str) -> str:
        return validate_clean_string(v, "Message")


# ==========================================
# Triage Schemas (FS06 Lab)
# ==========================================

class TriageCategory(str, enum.Enum):
    NETWORK = "Network"
    HARDWARE = "Hardware"
    SOFTWARE = "Software"
    ACCOUNT = "Account"
    GENERAL = "General"


class TriageRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=4000)

    @field_validator("title")
    @classmethod
    def validate_triage_title(cls, v: str) -> str:
        return validate_clean_string(v, "Title")

    @field_validator("description")
    @classmethod
    def validate_triage_description(cls, v: str) -> str:
        if v is None:
            return ""
        return v.strip()


class TriageResponse(BaseModel):
    category: TriageCategory
    priority: TicketPriority
    explanation: str = Field(min_length=1, max_length=1000)
    suggested_reply: str = Field(min_length=1, max_length=2000)

    @field_validator("explanation")
    @classmethod
    def validate_explanation(cls, v: str) -> str:
        return validate_clean_string(v, "Explanation")

    @field_validator("suggested_reply")
    @classmethod
    def validate_suggested_reply(cls, v: str) -> str:
        return validate_clean_string(v, "Suggested reply")


class TriageMetadata(BaseModel):
    latency_ms: float
    provider: str = "google-genai"
    status: str = "success"  # "success" or "fallback"
    retries: int = 0
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None


class TriageResult(TriageResponse):
    metadata: TriageMetadata


# ==========================================
# Knowledge-Base Semantic Search Schemas
# ==========================================

class KnowledgeBaseSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    top_k: int = Field(default=3, ge=1, le=10)

    @field_validator("query")
    @classmethod
    def validate_search_query(cls, v: str) -> str:
        return validate_clean_string(v, "Query")

    @field_validator("top_k", mode="before")
    @classmethod
    def reject_boolean_top_k(cls, v: object) -> object:
        if isinstance(v, bool):
            raise ValueError("top_k must be an integer")
        return v


class SimilarTicketMatch(BaseModel):
    ticket_id: int
    title: str
    category: str
    priority: str
    similarity_score: float = Field(ge=0.0, le=1.0)


class KnowledgeBaseSearchResponse(BaseModel):
    query: str
    top_k: int
    total_results: int
    results: list[SimilarTicketMatch]
