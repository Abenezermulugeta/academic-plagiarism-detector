# type: ignore
# pyright: reportMissingImports=false
# pylint: disable=import-error

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, BackgroundTasks, status, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import os
import uuid
import requests
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from pydantic import BaseModel
from enum import Enum
import hashlib
import jwt
import json

# Import RAG Service
try:
    from rag_service import rag_service
    RAG_AVAILABLE = True
except ImportError as e:
    RAG_AVAILABLE = False
    print(f"⚠️ RAG service not available: {e}")

# ----------------------------------------------------------
# ✅ FASTAPI APP CONFIGURATION
# ----------------------------------------------------------
app = FastAPI(
    title="Academic Assignment Helper API",
    description="RAG-powered assignment analysis and plagiarism detection",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# ----------------------------------------------------------
# ✅ CORS SETTINGS
# ----------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ----------------------------------------------------------
# ✅ CONSTANTS
# ----------------------------------------------------------
SECRET_KEY = os.getenv("SECRET_KEY", "supersecretkey")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60

N8N_WEBHOOK_URL = os.getenv("N8N_WEBHOOK_URL", "http://localhost:5678/webhook/assignment")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# ----------------------------------------------------------
# ✅ SECURITY SCHEME (FIXED - Using HTTPBearer instead of OAuth2PasswordBearer)
# ----------------------------------------------------------
security_scheme = HTTPBearer(auto_error=False)

# ----------------------------------------------------------
# ✅ ENUMS AND MODELS (FIXED)
# ----------------------------------------------------------
class Role(str, Enum):
    STUDENT = "student"
    INSTRUCTOR = "instructor"

class AssignmentStatus(str, Enum):
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"

class FileType(str, Enum):
    PDF = "pdf"
    DOCX = "docx"
    TXT = "txt"

# ✅ FIXED: Simple registration model without OAuth2 complexity
class RegisterRequest(BaseModel):
    email: str
    password: str
    full_name: str
    role: Role = Role.STUDENT
    student_id: Optional[str] = None
    department: Optional[str] = None

# ✅ FIXED: Simple login model
class LoginRequest(BaseModel):
    email: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    role: str

class UserResponse(BaseModel):
    email: str
    full_name: str
    role: Role
    student_id: Optional[str] = None
    department: Optional[str] = None
    created_at: datetime
    is_active: bool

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

class SourceResponse(BaseModel):
    id: int
    title: str
    authors: str
    publication_year: int
    abstract: str
    source_type: str

class UploadResponse(BaseModel):
    message: str
    filename: str
    job_id: str
    assignment_id: int
    status: str

# ----------------------------------------------------------
# ✅ STARTUP EVENT
# ----------------------------------------------------------
@app.on_event("startup")
async def startup_event():
    try:
        if RAG_AVAILABLE:
            rag_service.init_database()
            rag_service.populate_sample_data()
            print("✅ Database initialized successfully with sample data")
        else:
            print("⚠️ RAG service not available - running in limited mode")
    except Exception as e:
        print(f"⚠️ Database initialization warning: {e}")

# ----------------------------------------------------------
# ✅ HELPER FUNCTIONS (FIXED)
# ----------------------------------------------------------
def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta if expires_delta else timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

# ✅ FIXED: Simple user authentication
def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security_scheme)):
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    try:
        token = credentials.credentials
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        role: str = payload.get("role")
        
        if email is None or role is None:
            raise HTTPException(status_code=401, detail="Invalid token")
        
        return {
            "email": email,
            "role": Role(role),
            "full_name": payload.get("name", "")
        }
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

# ✅ FIXED: Mock user database (replace with real DB)
mock_users_db = {}

def create_mock_user(email: str, password: str, full_name: str, role: Role, student_id: Optional[str] = None, department: Optional[str] = None):
    """Create a mock user for testing"""
    mock_users_db[email] = {
        "email": email,
        "password_hash": hash_password(password),
        "full_name": full_name,
        "role": role,
        "student_id": student_id,
        "department": department,
        "created_at": datetime.utcnow(),
        "is_active": True
    }
    return mock_users_db[email]

def authenticate_user(email: str, password: str):
    """Authenticate user against mock database"""
    if email not in mock_users_db:
        return None
    
    user = mock_users_db[email]
    password_hash = hash_password(password)
    
    if user["password_hash"] == password_hash and user["is_active"]:
        return user
    return None

def extract_text_from_file(file_path: str, file_extension: str) -> str:
    """Extract text from different file formats"""
    try:
        if file_extension.lower() == '.pdf':
            # PDF text extraction
            import PyPDF2
            with open(file_path, 'rb') as file:
                reader = PyPDF2.PdfReader(file)
                text = ""
                for page in reader.pages:
                    text += page.extract_text()
                return text
        elif file_extension.lower() in ['.docx', '.doc']:
            # DOCX text extraction
            import docx
            doc = docx.Document(file_path)
            text = ""
            for paragraph in doc.paragraphs:
                text += paragraph.text + "\n"
            return text
        elif file_extension.lower() == '.txt':
            # TXT file
            with open(file_path, 'r', encoding='utf-8') as file:
                return file.read()
        else:
            return f"Unsupported file format: {file_extension}"
    except Exception as e:
        return f"Error extracting text: {str(e)}"

# ----------------------------------------------------------
# ✅ AUTH ROUTES (FIXED - No OAuth2 complexity)
# ----------------------------------------------------------
@app.post("/auth/register", response_model=UserResponse)
async def register_user(data: RegisterRequest):
    """Simple user registration"""
    if data.email in mock_users_db:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Validate student_id for students
    if data.role == Role.STUDENT and not data.student_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="student_id is required for students"
        )
    
    # Create user in mock database
    user = create_mock_user(
        email=data.email,
        password=data.password,
        full_name=data.full_name,
        role=data.role,
        student_id=data.student_id,
        department=data.department
    )
    
    return UserResponse(
        email=user["email"],
        full_name=user["full_name"],
        role=user["role"],
        student_id=user["student_id"],
        department=user["department"],
        created_at=user["created_at"],
        is_active=user["is_active"]
    )

@app.post("/auth/login", response_model=TokenResponse)
async def login_for_access_token(login_data: LoginRequest):
    """Simple login with email and password"""
    user = authenticate_user(login_data.email, login_data.password)
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password"
        )
    
    # Create access token
    access_token = create_access_token(
        data={
            "sub": user["email"],
            "role": user["role"].value,
            "name": user["full_name"]
        }
    )
    
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        role=user["role"].value
    )

# ----------------------------------------------------------
# ✅ UPLOAD ASSIGNMENT (JWT-protected) - SIMPLIFIED
# ----------------------------------------------------------
@app.post("/upload", response_model=UploadResponse)
async def upload_assignment(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user)
):
    """Upload assignment for analysis"""
    if current_user["role"] != Role.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only students can upload assignments"
        )

    # Create uploads directory if it doesn't exist
    os.makedirs("uploads", exist_ok=True)
    
    # Generate unique filename
    file_extension = os.path.splitext(file.filename)[1]
    unique_filename = f"{uuid.uuid4()}{file_extension}"
    file_path = os.path.join("uploads", unique_filename)
    
    # Save file
    with open(file_path, "wb") as buffer:
        content = await file.read()
        buffer.write(content)

    # Extract text from file
    extracted_text = extract_text_from_file(file_path, file_extension)
    
    # Generate job ID
    job_id = str(uuid.uuid4())[:8]

    # For now, return mock response since RAG service might not be available
    assignment_id = len(mock_users_db) + 1  # Mock assignment ID

    return UploadResponse(
        message="File uploaded successfully and analysis started",
        filename=file.filename,
        job_id=job_id,
        assignment_id=assignment_id,
        status="processing"
    )

# ----------------------------------------------------------
# ✅ ANALYSIS ENDPOINTS (SIMPLIFIED)
# ----------------------------------------------------------
@app.get("/analysis/{analysis_id}")
async def get_analysis_results(
    analysis_id: int,
    current_user: dict = Depends(get_current_user)
):
    """Retrieve mock analysis results"""
    # Return mock analysis data
    return {
        "id": analysis_id,
        "assignment_id": 1,
        "suggested_sources": [
            {
                "title": "Sample Academic Paper",
                "authors": "Researcher A, Researcher B",
                "publication_year": 2023,
                "source_type": "paper"
            }
        ],
        "plagiarism_score": 0.15,
        "flagged_sections": [],
        "research_suggestions": "Consider exploring more recent publications on this topic.",
        "citation_recommendations": "Use APA 7th edition format.",
        "confidence_score": 0.85,
        "analyzed_at": datetime.utcnow().isoformat()
    }

@app.get("/sources")
async def search_sources(
    query: str = Query(..., description="Search query for academic sources"),
    top_k: int = Query(5, description="Number of results to return"),
    current_user: dict = Depends(get_current_user)
):
    """Search academic sources via RAG (mock)"""
    # Return mock sources
    return [
        {
            "id": 1,
            "title": f"Research Paper on {query}",
            "authors": "Dr. Researcher",
            "publication_year": 2023,
            "abstract": f"This paper discusses important aspects of {query}.",
            "source_type": "paper"
        }
        for i in range(top_k)
    ]

# ----------------------------------------------------------
# ✅ USER PROFILE ENDPOINT
# ----------------------------------------------------------
@app.get("/profile", response_model=UserResponse)
async def get_user_profile(current_user: dict = Depends(get_current_user)):
    """Get current user profile"""
    user = mock_users_db.get(current_user["email"])
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    return UserResponse(
        email=user["email"],
        full_name=user["full_name"],
        role=user["role"],
        student_id=user.get("student_id"),
        department=user.get("department"),
        created_at=user["created_at"],
        is_active=user["is_active"]
    )

# ----------------------------------------------------------
# ✅ ROOT AND HEALTH ENDPOINTS
# ----------------------------------------------------------
@app.get("/")
async def root():
    return {
        "message": "Academic Assignment Helper API", 
        "status": "running",
        "authentication": "JWT",
        "version": "1.0.0"
    }

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "users_registered": len(mock_users_db),
        "rag_available": RAG_AVAILABLE
    }

# ----------------------------------------------------------
# ✅ CREATE SOME SAMPLE USERS ON STARTUP
# ----------------------------------------------------------
@app.on_event("startup")
async def create_sample_users():
    """Create sample users for testing"""
    create_mock_user(
        email="student@example.com",
        password="password123",
        full_name="John Student",
        role=Role.STUDENT,
        student_id="S12345",
        department="Computer Science"
    )
    
    create_mock_user(
        email="instructor@example.com",
        password="password123",
        full_name="Dr. Instructor",
        role=Role.INSTRUCTOR,
        department="Computer Science"
    )
    
    print("✅ Sample users created:")
    print("   📧 student@example.com / password123")
    print("   📧 instructor@example.com / password123")

# ----------------------------------------------------------
# ✅ APP START
# ----------------------------------------------------------
if __name__ == "__main__":
    import uvicorn
    print("🚀 Starting Academic Assignment Helper API with Simple JWT authentication...")
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)