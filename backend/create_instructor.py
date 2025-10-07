# instructor_routes.py
from fastapi import APIRouter, Depends, HTTPException, status
from typing import List, Dict, Any

router = APIRouter(prefix="/instructor", tags=["instructor"])

# Simple role checker (we'll improve this later)
def get_current_user_from_token():
    """Mock function - replace with your actual auth"""
    return {"email": "instructor@academichelper.com", "role": "instructor", "user_id": 1}

def require_instructor(current_user: dict):
    if current_user.get("role") != "instructor":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Instructor access required"
        )
    return current_user

@router.get("/dashboard")
async def instructor_dashboard():
    current_user = get_current_user_from_token()  # Mock for now
    require_instructor(current_user)
    return {
        "message": f"Welcome to Instructor Dashboard, {current_user['email']}",
        "role": current_user["role"],
        "dashboard_data": {
            "total_students": 45,
            "pending_assignments": 8,
            "average_plagiarism_score": 12.3,
            "recent_activity": [
                "Assignment 1 submitted by John Doe",
                "Assignment 2 analyzed - 15% plagiarism detected"
            ]
        }
    }

@router.get("/assignments")
async def get_all_assignments():
    current_user = get_current_user_from_token()  # Mock for now
    require_instructor(current_user)
    return {
        "assignments": [
            {
                "id": 1,
                "student_name": "John Doe",
                "filename": "research_paper.pdf",
                "status": "completed",
                "plagiarism_score": 12.5,
                "submitted_at": "2024-01-15T10:30:00"
            },
            {
                "id": 2, 
                "student_name": "Jane Smith",
                "filename": "essay.docx",
                "status": "processing",
                "plagiarism_score": None,
                "submitted_at": "2024-01-15T11:15:00"
            }
        ]
    }

@router.get("/analytics")
async def get_analytics():
    current_user = get_current_user_from_token()  # Mock for now
    require_instructor(current_user)
    return {
        "analytics": {
            "average_plagiarism_score": 15.2,
            "submission_rate": 87.5,
            "top_performers": ["John Doe", "Jane Smith", "Mike Johnson"],
            "common_issues": ["Missing citations", "Poor structure", "Grammar issues"]
        }
    }