from fastapi import APIRouter

router = APIRouter()

@router.get("/")
def get_instructors():
    return [
        {"id": 1, "name": "Mr. John"},
        {"id": 2, "name": "Ms. Sara"}
    ]
