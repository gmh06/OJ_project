import json
import os
from typing import Dict, List, Optional
from app.responses import error_response
import app.users as users


submission_database = {}
"""
k = submission_id

v = {
    "submission_id": int,
    "problem_id": str,
    "language": str,
    "code": str,
    "user_id": int,
    "status": str,
    "score": int,
    "counts": int,
    }
"""
_submission_counter = 0

REQUIRED_FIELDS: List[str] = [
    "problem_id",
    "language",
    "code",
]

def _next_submission_id() -> int:
    global _submission_counter
    _submission_counter += 1
    return _submission_counter

def validate_submission_fields(submission: Dict):
    if not isinstance(submission, dict):
        error_response(400, "invalid submission payload")

    for field in REQUIRED_FIELDS:
        if field not in submission or submission[field] in (None, ""):
            error_response(400, f"missing field: {field}")
    
    if not isinstance(submission.get("problem_id"), str):
        error_response(400, "problem_id must be a string")
    if not isinstance(submission.get("language"), str):
        error_response(400, "language must be a string")
    if not isinstance(submission.get("code"), str):
        error_response(400, "code must be a string")

def create_submission(problem_id: str, language: str, code: str, user_id: int) -> Dict:
    submission_id = _next_submission_id()
    submission = {
        "submission_id": submission_id,
        "problem_id": problem_id,
        "language": language,
        "code": code,
        "user_id": user_id,
        "status": "pending",
        "score": 0,
        "counts": 0,
    }
    
    users.increment_submit_count(user_id)
    
    submission_database[submission_id] = submission
    return {
        "submission_id": submission_id,
        "status": "pending",
    }








def reset() -> None:
    global _submission_counter
    _submission_counter = 0
    submission_database.clear()