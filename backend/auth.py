# type: ignore
# pyright: reportMissingImports=false
# pylint: disable=import-error
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
import os
import jwt 
from fastapi import HTTPException, status, Depends
from fastapi.security import OAuth2PasswordBearer, HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
import hashlib
import bcrypt
from models import UserRole, UserResponse, RegisterRequest, LoginRequest

# Import RAG Service for database operations
from rag_service import rag_service

# JWT Configuration
JWT_SECRET = os.getenv("JWT_SECRET", "your-super-secret-jwt-key-change-in-production")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24 hours

# OAuth2 scheme for token endpoints
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")

# HTTP Bearer for other endpoints
security = HTTPBearer()

# Password hashing with bcrypt (production-ready)
def hash_password(password: str) -> str:
    """Hash password using bcrypt"""
    # Convert to bytes and hash with salt
    password_bytes = password.encode('utf-8')
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password_bytes, salt)
    return hashed.decode('utf-8')

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its bcrypt hash"""
    try:
        password_bytes = plain_password.encode('utf-8')
        hashed_bytes = hashed_password.encode('utf-8')
        return bcrypt.checkpw(password_bytes, hashed_bytes)
    except Exception:
        return False

# Authentication Functions
def get_user_from_db(email: str, role: UserRole) -> Optional[Dict[str, Any]]:
    """Get user from database based on role"""
    cursor = rag_service.conn.cursor()
    
    if role == UserRole.STUDENT:
        cursor.execute("SELECT * FROM students WHERE email = ?", (email,))
    elif role == UserRole.INSTRUCTOR:
        cursor.execute("SELECT * FROM instructors WHERE email = ?", (email,))
    else:
        return None
    
    user = cursor.fetchone()
    if user:
        return dict(user)
    return None

def authenticate_user(email: str, password: str, role: UserRole) -> Optional[Dict[str, Any]]:
    """Authenticate user with email, password and role"""
    user = get_user_from_db(email, role)
    if not user:
        return None
    
    if not verify_password(password, user['password_hash']):
        return None
    
    return user

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create JWT access token"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({
        "exp": expire,
        "iat": datetime.utcnow(),
        "type": "access"
    })
    
    encoded_jwt = jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return encoded_jwt

async def get_current_user(token: str = Depends(oauth2_scheme)) -> Dict[str, Any]:
    """Dependency to get current user from JWT token"""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        email: str = payload.get("sub")
        role: str = payload.get("role")
        if email is None or role is None:
            raise credentials_exception
        
        # Verify user still exists in database
        user = get_user_from_db(email, UserRole(role))
        if user is None:
            raise credentials_exception
        
        return {
            "email": email,
            "role": UserRole(role),
            "full_name": user.get("full_name"),
            "student_id": user.get("student_id"),
            "department": user.get("department")
        }
        
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired"
        )
    except jwt.PyJWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Authentication error: {str(e)}"
        )

async def get_current_active_user(current_user: dict = Depends(get_current_user)) -> dict:
    """Dependency to get current active user"""
    # In a real system, you might check if user is disabled/suspended
    # For now, we assume all users are active once authenticated
    return current_user

async def require_role(required_role: UserRole, current_user: dict = Depends(get_current_user)) -> dict:
    """Dependency to require specific user role"""
    if current_user["role"] != required_role:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Requires {required_role.value} role"
        )
    return current_user

async def require_student(current_user: dict = Depends(get_current_user)) -> dict:
    """Dependency to require student role"""
    return await require_role(UserRole.STUDENT, current_user)

async def require_instructor(current_user: dict = Depends(get_current_user)) -> dict:
    """Dependency to require instructor role"""
    return await require_role(UserRole.INSTRUCTOR, current_user)

async def require_admin(current_user: dict = Depends(get_current_user)) -> dict:
    """Dependency to require admin role"""
    return await require_role(UserRole.ADMIN, current_user)

# User Registration Functions
def register_student(email: str, password: str, full_name: str, student_id: str) -> Dict[str, Any]:
    """Register a new student"""
    cursor = rag_service.conn.cursor()
    
    # Check if email already exists
    cursor.execute("SELECT id FROM students WHERE email = ?", (email,))
    if cursor.fetchone():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Hash password
    hashed_password = hash_password(password)
    
    try:
        cursor.execute("""
            INSERT INTO students (email, password_hash, full_name, student_id)
            VALUES (?, ?, ?, ?)
        """, (email, hashed_password, full_name, student_id))
        rag_service.conn.commit()
        
        # Get the created user
        cursor.execute("SELECT * FROM students WHERE email = ?", (email,))
        user = cursor.fetchone()
        
        return {
            "email": user["email"],
            "full_name": user["full_name"],
            "student_id": user["student_id"],
            "role": UserRole.STUDENT,
            "created_at": user["created_at"],
            "is_active": True
        }
        
    except Exception as e:
        rag_service.conn.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Registration failed: {str(e)}"
        )

def register_instructor(email: str, password: str, full_name: str, department: str = None) -> Dict[str, Any]:
    """Register a new instructor"""
    cursor = rag_service.conn.cursor()
    
    # Check if email already exists
    cursor.execute("SELECT id FROM instructors WHERE email = ?", (email,))
    if cursor.fetchone():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Hash password
    hashed_password = hash_password(password)
    
    try:
        cursor.execute("""
            INSERT INTO instructors (email, password_hash, full_name, department)
            VALUES (?, ?, ?, ?)
        """, (email, hashed_password, full_name, department))
        rag_service.conn.commit()
        
        # Get the created user
        cursor.execute("SELECT * FROM instructors WHERE email = ?", (email,))
        user = cursor.fetchone()
        
        return {
            "email": user["email"],
            "full_name": user["full_name"],
            "department": user["department"],
            "role": UserRole.INSTRUCTOR,
            "created_at": user["created_at"],
            "is_active": True
        }
        
    except Exception as e:
        rag_service.conn.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Registration failed: {str(e)}"
        )

# Token verification for external use
def verify_token(token: str) -> Dict[str, Any]:
    """Verify JWT token and return payload"""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired"
        )
    except jwt.PyJWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {str(e)}"
        )

# Password reset functionality
def initiate_password_reset(email: str, role: UserRole) -> bool:
    """Initiate password reset process"""
    user = get_user_from_db(email, role)
    if not user:
        # Don't reveal whether user exists for security
        return True
    
    # In a real implementation, you would:
    # 1. Generate a reset token
    # 2. Store it in database with expiration
    # 3. Send email with reset link
    
    # For now, just return success
    return True

def reset_password(token: str, new_password: str, role: UserRole) -> bool:
    """Reset password using reset token"""
    # In a real implementation, you would:
    # 1. Verify the reset token from database
    # 2. Check expiration
    # 3. Update password
    
    # For now, this is a placeholder
    return False

# Token refresh functionality
def create_refresh_token(data: dict) -> str:
    """Create JWT refresh token"""
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(days=30)  # 30 days for refresh tokens
    
    to_encode.update({
        "exp": expire,
        "iat": datetime.utcnow(),
        "type": "refresh"
    })
    
    encoded_jwt = jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return encoded_jwt

def refresh_access_token(refresh_token: str) -> Optional[str]:
    """Refresh access token using refresh token"""
    try:
        payload = jwt.decode(refresh_token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        if payload.get("type") != "refresh":
            return None
        
        email = payload.get("sub")
        role = payload.get("role")
        if not email or not role:
            return None
        
        # Verify user still exists
        user = get_user_from_db(email, UserRole(role))
        if not user:
            return None
        
        # Create new access token
        new_access_token = create_access_token({
            "sub": email,
            "role": role
        })
        
        return new_access_token
        
    except jwt.PyJWTError:
        return None

# Utility functions
def get_user_profile(email: str, role: UserRole) -> Optional[Dict[str, Any]]:
    """Get user profile information"""
    user = get_user_from_db(email, role)
    if not user:
        return None
    
    return {
        "email": user["email"],
        "full_name": user["full_name"],
        "role": role,
        "student_id": user.get("student_id"),
        "department": user.get("department"),
        "created_at": user["created_at"],
        "is_active": True
    }

def update_user_profile(email: str, role: UserRole, updates: Dict[str, Any]) -> bool:
    """Update user profile information"""
    cursor = rag_service.conn.cursor()
    
    try:
        if role == UserRole.STUDENT:
            if 'full_name' in updates:
                cursor.execute(
                    "UPDATE students SET full_name = ? WHERE email = ?",
                    (updates['full_name'], email)
                )
            if 'student_id' in updates:
                cursor.execute(
                    "UPDATE students SET student_id = ? WHERE email = ?",
                    (updates['student_id'], email)
                )
        elif role == UserRole.INSTRUCTOR:
            if 'full_name' in updates:
                cursor.execute(
                    "UPDATE instructors SET full_name = ? WHERE email = ?",
                    (updates['full_name'], email)
                )
            if 'department' in updates:
                cursor.execute(
                    "UPDATE instructors SET department = ? WHERE email = ?",
                    (updates['department'], email)
                )
        
        rag_service.conn.commit()
        return True
        
    except Exception:
        rag_service.conn.rollback()
        return False