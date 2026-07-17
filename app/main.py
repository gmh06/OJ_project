from typing import Optional, Dict
import asyncio
import uuid
from fastapi import FastAPI, Request, Depends, UploadFile, File
from fastapi.exceptions import HTTPException
from fastapi.responses import JSONResponse
from starlette.middleware.sessions import SessionMiddleware
import json


import app.problems as problems
import app.users as users
import app.submissions as submissions
import app.languages as languages
import app.logs as logs
from app.responses import success_response, error_response

app = FastAPI(
    title="OJ System - Muhao Ge",
    description="A online judge system for programming assignments coded by Muhao Ge",
    version="1.0.0"
)

# Session middleware for authentication
app.add_middleware(SessionMiddleware, secret_key="secret_key")

# Session store (server-side storage)
session_store: Dict[str, Dict] = {}
"""
Server-side session storage.
k = session_id (str, uuid4 hex)
v = session data dict {"user_id": int, ...}
"""


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """
    Convert HTTPException raised by auth dependencies (users.get_current_user /
    users.require_admin) into the project-wide {code, msg, data} JSON format,
    so that every API response (success or error) shares the same structure.
    """
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "code": exc.status_code,
            "msg": str(exc.detail),
            "data": None
        }
    )


# Step 1

@app.get("/api/problems/")
async def get_problems(request: Request, current_user: Dict = Depends(users.get_current_user)):
    return success_response(data=problems.get_problems())


@app.post("/api/problems/")
async def create_problem(request: Request, current_user: Dict = Depends(users.get_current_user)):
    try:
        body = await request.json()
    except Exception:
        error_response(400, "invalid json body")

    problems.validate_problem_fields(body)

    if body["id"] in problems.problem_database:
        error_response(409, "problem id already exists")

    problems.create_problem(body)
    return success_response(msg="add success", data={"id": body["id"]})


@app.delete("/api/problems/{problem_id}")
async def delete_problem(request: Request, problem_id: str, current_user: Dict = Depends(users.require_admin)):
    
    if not problems.delete_problem(problem_id):
        error_response(404, "problem not found")
    return success_response(msg="delete success", data={"id": problem_id})


@app.get("/api/problems/{problem_id}")
async def get_problem(request: Request, problem_id: str, current_user: Dict = Depends(users.get_current_user)):
    problem = problems.get_problem(problem_id)
    if problem is None:
        error_response(404, "problem not found")
    return success_response(data=problem)


# Step 2 & 3

@app.post("/api/submissions/")
async def create_submission(request: Request, current_user: Dict = Depends(users.get_current_user)):
    try:
        body = await request.json()
    except Exception:
        error_response(400, "invalid json body")
        
    submissions.validate_submission_fields(body)
        
    problem_id = body.get("problem_id")
    language = body.get("language")
    code = body.get("code")
    user_id = current_user["user_id"]
    
    created_submission = submissions.create_submission(problem_id, language, code, user_id)
    
    asyncio.create_task(asyncio.to_thread(submissions.judge_submission, created_submission["submission_id"]))
        
    return success_response(msg="success", data=created_submission)
            

@app.get("/api/submissions/{submission_id}")
async def get_submission(request: Request, submission_id: int, current_user: Dict = Depends(users.get_current_user)):
    submission = submissions.get_submission(submission_id)
    if submission is None:
        error_response(404, "submission not found")
    
    if current_user["role"] != "admin" and submission["user_id"] != current_user["user_id"]:
        error_response(403, "forbidden")
    
    return success_response(msg="success", data={
        "score": submission["score"],
        "counts": submission["counts"],
    })


@app.get("/api/submissions/")
async def get_submissions(request: Request, current_user: Dict = Depends(users.get_current_user)):
    user_id_str = request.query_params.get("user_id")
    problem_id = request.query_params.get("problem_id")
    
    if not user_id_str and not problem_id:
        error_response(400, "missing user_id or problem_id")
    
    user_id = int(user_id_str) if user_id_str else None
    
    total, subs = submissions.get_submissions_by_filter(user_id, problem_id)
    
    return success_response(msg="success", data={
        "total": total,
        "submissions": subs
    })


@app.put("/api/submissions/{submission_id}/rejudge")
async def rejudge_submission(request: Request, submission_id: int, current_admin: Dict = Depends(users.require_admin)):
    submission = submissions.get_submission(submission_id)
    if submission is None:
        error_response(404, "submission not found")
        
    asyncio.create_task(asyncio.to_thread(submissions.judge_submission, submission_id))
    
    return success_response(msg="rejudge started", data={
        "submission_id": submission_id,
        "status": "pending"
    })


@app.post("/api/languages/")
async def create_language(request: Request, current_user: Dict = Depends(users.get_current_user)):
    try:
        body = await request.json()
    except Exception:
        error_response(400, "invalid json body")

    languages.validate_language_fields(body)

    ret = languages.create_language(body)
    return success_response(msg="language registered", data=ret)


@app.get("/api/languages/")
async def get_languages(request: Request):
    return success_response(data=languages.get_languages())



# Step 4


@app.post("/api/auth/login")
async def login(request: Request):
    try:
        body = await request.json()
    except Exception:
        error_response(400, "invalid json body")

    username = body.get("username")
    password = body.get("password")

    if not username or not password:
        error_response(400, "missing fields")

    user = users.verify_user(username, password)
    if user is None:
        error_response(401, "invalid username or password")

    if user["role"] == "banned":
        error_response(403, "user is banned")

    # Generate unique session ID using uuid4
    session_id = uuid.uuid4().hex
    
    # Store session data in server-side storage
    session_data = {
        "user_id": user["user_id"],
        "username": user["username"],
        "role": user["role"],
    }
    session_store[session_id] = session_data
    
    # Store session ID in the cookie-based session (for compatibility)
    request.session["session_id"] = session_id
    request.session["user_id"] = user["user_id"]
    request.session["username"] = user["username"]
    request.session["role"] = user["role"]

    return success_response(msg="login success", data={
        "user_id": user["user_id"],
        "username": user["username"],
        "role": user["role"],
    })


@app.post("/api/auth/logout")
async def logout(request: Request, current_user: Dict = Depends(users.get_current_user)):
    # Get session ID and clear from server-side storage
    session_id = request.session.get("session_id")
    if session_id and session_id in session_store:
        del session_store[session_id]
    
    # Clear cookie-based session
    request.session.clear()
    return success_response(msg="logout success", data=None)


@app.post("/api/users/admin")
async def create_admin_account(request: Request, current_admin: Dict = Depends(users.require_admin)):
    try:
        body = await request.json()
    except Exception:
        error_response(400, "invalid json body")

    username = body.get("username")
    password = body.get("password")

    if not username or not password or not isinstance(username, str) or not isinstance(password, str):
        error_response(400, "missing fields")
    if not (3 <= len(username) <= 40):
        error_response(400, "username length must be between 3 and 40")
    if len(password) < 6:
        error_response(400, "password length must be at least 6")

    new_admin = users.create_user(username, password, role="admin")

    return success_response(data={
        "user_id": new_admin["user_id"],
        "username": new_admin["username"],
    })


@app.post("/api/users/")
async def register(request: Request):
    try:
        body = await request.json()
    except Exception:
        error_response(400, "invalid json body")

    username = body.get("username")
    password = body.get("password")

    if not username or not password or not isinstance(username, str) or not isinstance(password, str):
        error_response(400, "missing fields")
    if not (3 <= len(username) <= 40):
        error_response(400, "username length must be between 3 and 40")
    if len(password) < 6:
        error_response(400, "password length must be at least 6")

    new_user = users.create_user(username, password, role="user")

    return success_response(msg="register success", data=users.to_public_dict(new_user))


@app.get("/api/users/{user_id}")
async def get_user(request: Request, user_id: int, current_user: Dict = Depends(users.get_current_user)):
    if current_user["user_id"] != user_id and current_user["role"] != "admin":
        error_response(403, "forbidden")

    target_user = users.get_user_by_id(user_id)
    if target_user is None:
        error_response(404, "user not found")

    return success_response(data=users.to_public_dict(target_user))


@app.put("/api/users/{user_id}/role")
async def update_user_role(request: Request, user_id: int, current_admin: Dict = Depends(users.require_admin)):
    try:
        body = await request.json()
    except Exception:
        error_response(400, "invalid json body")

    new_role = body.get("role")
    if new_role not in ("user", "admin", "banned"):
        error_response(400, "invalid role")

    if users.get_user_by_id(user_id) is None:
        error_response(404, "user not found")

    users.update_user_role(user_id, new_role)
    return success_response(msg="role updated", data={"user_id": user_id, "role": new_role})


@app.get("/api/users/")
async def get_users(
    request: Request,
    current_admin: Dict = Depends(users.require_admin),
    page: Optional[int] = None,
    page_size: Optional[int] = None,
):
    if page is not None and page_size is None:
        error_response(400, "page_size is required when page is provided")

    total, user_list = users.get_all_users(page, page_size)
    return success_response(data={
        "total": total,
        "users": [users.to_public_dict(u) for u in user_list],
    })


# Step 5

@app.get("/api/submissions/{submission_id}/log")
async def get_submission_log(request: Request, submission_id: int, current_user: Dict = Depends(users.get_current_user)):
    submission = submissions.get_submission(submission_id)
    if submission is None:
        error_response(404, "submission not found")
    
    problem = problems.get_problem(submission["problem_id"])
    if current_user["role"] != "admin" and current_user["user_id"] != submission["user_id"] and not problem["public_cases"]:
        logs.record_access_log(current_user["user_id"], submission["problem_id"], 403)
        error_response(403, "forbidden")
        
    logs.record_access_log(current_user["user_id"], submission["problem_id"], 200)

    return success_response(msg="success", data={
        "details": submission["details"],
        "score": submission["score"],
        "counts": submission["counts"],
    })
    
    
@app.put("/api/problems/{problem_id}/log_visibility")
async def update_problem_log_visibility(request: Request, problem_id: str, current_admin: Dict = Depends(users.require_admin)):
    problem = problems.get_problem(problem_id)
    if problem is None:
        error_response(404, "problem not found")
    
    try:
        body = await request.json()
    except Exception:
        error_response(400, "invalid json body")
        
    log_visibility = body.get("public_cases")
    if log_visibility is None:
        error_response(400, "missing fields")
    
    problem["public_cases"] = log_visibility
    
    return success_response(msg="log visibility updated", data={
        "problem_id": problem_id,
        "public_cases": log_visibility,
    })
    
    
@app.get("/api/logs/access/")
async def get_access_logs(request: Request, current_admin: Dict = Depends(users.require_admin)):
    """
    Retrieve access audit logs with optional filters and pagination.

    Query Parameters:
        user_id: Filter logs by user ID
        problem_id: Filter logs by problem ID
        page: Page number (1-based)
        page_size: Number of items per page

    Returns:
        Object containing total count and log entries.
    """
    user_id_str = request.query_params.get("user_id")
    problem_id = request.query_params.get("problem_id")
    page_str = request.query_params.get("page")
    page_size_str = request.query_params.get("page_size")

    # Convert user_id from string to int if provided
    user_id = None
    if user_id_str is not None:
        try:
            user_id = int(user_id_str)
        except ValueError:
            error_response(400, "invalid user_id format")

    # Parse pagination parameters
    page = None
    page_size = None
    if page_str is not None:
        try:
            page = int(page_str)
        except ValueError:
            error_response(400, "invalid page format")
    if page_size_str is not None:
        try:
            page_size = int(page_size_str)
        except ValueError:
            error_response(400, "invalid page_size format")

    # Validate pagination
    if page is not None and page_size is None:
        error_response(400, "page_size is required when page is provided")

    total, logs_result = logs.get_access_logs(user_id=user_id, problem_id=problem_id, page=page, page_size=page_size)

    return success_response(msg="success", data={
        "total": total,
        "logs": logs_result
    })


# Step 6

@app.post("/api/reset/")
async def reset_system(request: Request, current_admin: Dict = Depends(users.require_admin)):
    problems.reset()
    users.reset()
    languages.reset()
    submissions.reset()
    logs.reset()
    
    # Clear all server-side sessions
    session_store.clear()
    
    # Clear cookie-based session
    request.session.clear()
    
    return success_response(msg="system reset successfully", data=None)


@app.get("/api/export/")
async def export_system(request: Request, current_admin: Dict = Depends(users.require_admin)):
    system = {}
    system["users"] = list(users.users_database.values())
    system["problems"] = list(problems.problem_database.values())
    system["submissions"] = list(submissions.submission_database.values())
    return success_response(msg="success", data=system)
    

@app.post("/api/import/")
async def import_system(request: Request, file: UploadFile = File(None), current_admin: Dict = Depends(users.require_admin)):
    """
    Import system data (users, problems, submissions).
    
    Args:
        request: The HTTP request.
        current_admin: The current admin user (from dependency).
    
    Returns:
        Success response with import statistics.
    """
    if file is None:
        try:
            data = await request.json()
        except Exception:
            error_response(400, "invalid json body")
    else:
        if not file.filename.endswith(".json"):
            error_response(400, "invalid file type")

        try:        
            content = await file.read()
            data = json.loads(content.decode("utf-8"))
        except Exception:
            error_response(400, "invalid json content")
        
    # Validate required fields exist
    if "users" not in data or "problems" not in data or "submissions" not in data:
        error_response(400, "missing fields: users, problems, submissions are required")
        
    # Validate field types
    if not isinstance(data["users"], list):
        error_response(400, "users must be a list")
    if not isinstance(data["problems"], list):
        error_response(400, "problems must be a list")
    if not isinstance(data["submissions"], list):
        error_response(400, "submissions must be a list")
        
    import_users_data = data.get("users")
    import_problems_data = data.get("problems")
    import_submissions_data = data.get("submissions")

    users.import_users(import_users_data)
    problems.import_problems(import_problems_data)
    submissions.import_submissions(import_submissions_data)
    
    return success_response(msg="import success", data=None)