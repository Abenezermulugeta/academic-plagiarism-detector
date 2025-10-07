# type: ignore
from pydantic import BaseModel, Field, validator
from sqlalchemy import Column, Integer, String, Text, DateTime
from pgvector.sqlalchemy import Vector
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum
import uuid
import re

# ===== ENUMS =====
class UserRole(str, Enum):
    STUDENT = "student"
    INSTRUCTOR = "instructor" 
    ADMIN = "admin"

class AssignmentStatus(str, Enum):
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    ANALYZING = "analyzing"
    COMPLETED = "completed"
    FAILED = "failed"

class FileType(str, Enum):
    PDF = "pdf"
    DOCX = "docx"
    TXT = "txt"

class SourceType(str, Enum):
    RESEARCH_PAPER = "research_paper"
    TEXTBOOK = "textbook"
    CONFERENCE_PAPER = "conference_paper"
    JOURNAL_ARTICLE = "journal_article"
    WEBSITE = "website"
    THESIS = "thesis"
    COURSE_MATERIAL = "course_material"

class AnalysisType(str, Enum):
    PLAGIARISM_CHECK = "plagiarism_check"
    SOURCE_SUGGESTION = "source_suggestion"
    RESEARCH_GAP = "research_gap"
    WRITING_STYLE = "writing_style"
    CITATION_ANALYSIS = "citation_analysis"

# ===== AUTH MODELS =====
class RegisterRequest(BaseModel):
    email: str = Field(..., description="User email address")
    password: str = Field(..., min_length=6, max_length=100)
    full_name: str = Field(..., min_length=2, max_length=100)
    role: UserRole = Field(default=UserRole.STUDENT)
    student_id: Optional[str] = Field(None, min_length=3, max_length=20)
    department: Optional[str] = Field(None, min_length=2, max_length=100)

    @validator('email')
    def validate_email(cls, v):
        if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', v):
            raise ValueError('Invalid email format')
        return v.lower()

    @validator('student_id')
    def validate_student_id(cls, v, values):
        if values.get('role') == UserRole.STUDENT and not v:
            raise ValueError('student_id is required for students')
        return v

class LoginRequest(BaseModel):
    email: str = Field(..., description="User email address")
    password: str = Field(..., min_length=1)
    role: UserRole = Field(default=UserRole.STUDENT)

class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    expires_in: Optional[int] = 3600

class UserResponse(BaseModel):
    email: str
    full_name: str
    role: UserRole
    student_id: Optional[str] = None
    department: Optional[str] = None
    created_at: datetime
    is_active: bool = True

    class Config:
        from_attributes = True

# ===== ASSIGNMENT MODELS =====
class AssignmentBase(BaseModel):
    filename: str
    original_text: Optional[str] = None
    topic: Optional[str] = None
    academic_level: Optional[str] = None
    word_count: Optional[int] = None

class AssignmentCreate(AssignmentBase):
    student_id: int
    file_path: Optional[str] = None

class AssignmentResponse(AssignmentBase):
    id: int
    student_id: int
    status: AssignmentStatus
    uploaded_at: datetime

    class Config:
        from_attributes = True

class UploadResponse(BaseModel):
    message: str
    filename: str
    job_id: str
    assignment_id: int
    status: str

# ===== ANALYSIS MODELS =====
class AnalysisResultBase(BaseModel):
    suggested_sources: List[Dict[str, Any]] = Field(default_factory=list)
    plagiarism_score: float = Field(0.0, ge=0, le=100)
    flagged_sections: List[Dict[str, Any]] = Field(default_factory=list)
    research_suggestions: Optional[str] = None
    citation_recommendations: Optional[str] = None
    confidence_score: float = Field(0.0, ge=0, le=1)

class AnalysisResultCreate(AnalysisResultBase):
    assignment_id: int

class AnalysisResultResponse(AnalysisResultBase):
    id: int
    assignment_id: int
    analyzed_at: datetime

    class Config:
        from_attributes = True

class AnalysisResponse(BaseModel):
    id: int
    assignment_id: int
    suggested_sources: List[Dict[str, Any]]
    plagiarism_score: float
    flagged_sections: List[Dict[str, Any]]
    research_suggestions: str
    citation_recommendations: str
    confidence_score: float
    analyzed_at: datetime

# ===== SOURCE MODELS =====
class AcademicSourceBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=500)
    authors: str = Field(..., min_length=1, max_length=500)
    publication_year: int = Field(..., ge=1900, le=2030)
    abstract: Optional[str] = None
    full_text: Optional[str] = None
    source_type: SourceType = SourceType.RESEARCH_PAPER

class AcademicSourceCreate(AcademicSourceBase):
    keywords: Optional[str] = None

class AcademicSourceResponse(AcademicSourceBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True

class SourceResponse(BaseModel):
    id: int
    title: str
    authors: str
    publication_year: int
    abstract: str
    source_type: str
    relevance_score: Optional[float] = None

class SearchSourcesRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
    top_k: int = Field(default=5, ge=1, le=20)
    source_types: Optional[List[SourceType]] = None

class SearchSourcesResponse(BaseModel):
    query: str
    top_k: int
    total_results: int
    sources: List[SourceResponse]
    search_time: Optional[float] = None

# ===== PLAGIARISM MODELS =====
class PlagiarismMatch(BaseModel):
    source_title: str
    source_authors: Optional[str] = None
    similarity_percentage: float = Field(..., ge=0, le=100)
    matched_text: str
    source_type: SourceType
    source_id: Optional[int] = None

class FlaggedSection(BaseModel):
    text: str
    similarity: float
    source_id: Optional[int] = None
    reason: str

# ===== WEBHOOK & BACKGROUND TASK MODELS =====
class WebhookPayload(BaseModel):
    job_id: str
    filename: str
    student_email: str
    file_path: Optional[str] = None
    extracted_text: Optional[str] = None
    assignment_id: Optional[int] = None
    timestamp: datetime

class N8NWebhookResponse(BaseModel):
    status: str
    message: str
    analysis_id: Optional[int] = None
    processing_time: Optional[float] = None

# ===== HEALTH & SYSTEM MODELS =====
class HealthCheck(BaseModel):
    status: str
    timestamp: datetime
    database_status: str
    service_version: str = "1.0.0"

class SystemStats(BaseModel):
    total_students: int
    total_instructors: int
    total_assignments: int
    total_analyses: int
    average_processing_time: Optional[float] = None

# ===== ERROR RESPONSE MODELS =====
class ErrorResponse(BaseModel):
    error: str
    code: str
    details: Optional[Dict[str, Any]] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class ValidationErrorItem(BaseModel):
    loc: List[str]
    msg: str
    type: str

class ValidationErrorResponse(BaseModel):
    detail: List[ValidationErrorItem]

# ===== ASSIGNMENT ANALYSIS COMPOSITE MODELS =====
class AssignmentAnalysisResponse(BaseModel):
    assignment: AssignmentResponse
    analysis: Optional[AnalysisResultResponse] = None

class StudentAssignmentSummary(BaseModel):
    id: int
    filename: str
    topic: Optional[str] = None
    word_count: Optional[int] = None
    status: AssignmentStatus
    uploaded_at: datetime
    plagiarism_score: Optional[float] = None
    confidence_score: Optional[float] = None

# ===== CONFIGURATION MODELS =====
class RAGConfig(BaseModel):
    top_k: int = 5
    similarity_threshold: float = 0.7
    enable_keyword_search: bool = True
    enable_semantic_search: bool = True

class PlagiarismConfig(BaseModel):
    similarity_threshold: float = 0.8
    min_match_length: int = 10
    check_academic_database: bool = True

class AnalysisConfig(BaseModel):
    enable_plagiarism_check: bool = True
    enable_source_suggestion: bool = True
    enable_research_suggestions: bool = True
    enable_citation_recommendations: bool = True
    rag_config: RAGConfig = Field(default_factory=RAGConfig)
    plagiarism_config: PlagiarismConfig = Field(default_factory=PlagiarismConfig)

# ===== NOTIFICATION MODELS =====
class NotificationBase(BaseModel):
    title: str
    message: str
    notification_type: str = "info"

class EmailNotification(NotificationBase):
    to_email: str
    subject: str

class SlackNotification(NotificationBase):
    channel: str
    webhook_url: str

# ===== COMPATIBILITY MODELS FOR MAIN.PY =====
class OAuth2LoginRequest(BaseModel):
    username: str
    password: str
    scope: Optional[str] = ""

class BackgroundTaskRequest(BaseModel):
    job_id: str
    filename: str
    user_email: str
    file_path: str
    extracted_text: str
    assignment_id: int

# ===== DATABASE ROW MODELS FOR RAG SERVICE COMPATIBILITY =====
class StudentDB(BaseModel):
    id: int
    email: str
    password_hash: str
    full_name: str
    student_id: str
    created_at: datetime

    class Config:
        from_attributes = True

class InstructorDB(BaseModel):
    id: int
    email: str
    password_hash: str
    full_name: str
    department: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

class AssignmentDB(BaseModel):
    id: int
    student_id: int
    filename: str
    original_text: Optional[str] = None
    file_path: Optional[str] = None
    topic: Optional[str] = None
    academic_level: Optional[str] = None
    word_count: Optional[int] = None
    status: AssignmentStatus = AssignmentStatus.UPLOADED
    uploaded_at: datetime

    class Config:
        from_attributes = True

class AnalysisResultDB(BaseModel):
    id: int
    assignment_id: int
    suggested_sources: str  # JSON stored as string in SQLite
    plagiarism_score: float
    flagged_sections: str   # JSON stored as string in SQLite
    research_suggestions: Optional[str] = None
    citation_recommendations: Optional[str] = None
    confidence_score: float
    analyzed_at: datetime

    class Config:
        from_attributes = True

class AcademicSourceDB(BaseModel):
    id: int
    title: str
    authors: str
    publication_year: int
    abstract: Optional[str] = None
    full_text: Optional[str] = None
    source_type: str
    keywords: Optional[str] = None
    embedding: Optional[bytes] = None  # For vector storage simulation
    created_at: datetime

    class Config:
        from_attributes = True