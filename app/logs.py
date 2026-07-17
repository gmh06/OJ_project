from datetime import datetime
from typing import List, Dict, Optional


# Access audit logs database
access_logs_database = []
"""
List of access records:
{
    "user_id": int,
    "problem_id": str,
    "action": str("view_log"),
    "time": str,  # "YYYY-MM-DD"
    "status": int,  # HTTP status code
}
"""


def record_access_log(user_id: int, problem_id: str, status: int) -> None:
    """
    Record an access log entry when a user views a submission log.

    Args:
        user_id: The ID of the user accessing the log.
        submission_id: The ID of the submission being accessed.
        problem_id: The ID of the problem associated with the submission.
    """

    access_log = {
        "user_id": user_id,
        "action": "view_log",
        "problem_id": problem_id,
        "time": datetime.now().strftime("%Y-%m-%d"),
        "status": status,
    }
    access_logs_database.append(access_log)


def get_access_logs(user_id: Optional[int] = None, problem_id: Optional[str] = None, page: Optional[int] = None, page_size: Optional[int] = None) -> tuple:
    """
    Retrieve access logs with optional filters and pagination.

    Args:
        user_id: Filter by user ID.
        problem_id: Filter by problem ID.
        page: 1-based page number. If None, no pagination is applied.
        page_size: Number of items per page.

    Returns:
        Tuple[int, List[Dict]]: (total count, log entries matching the filters).
    """
    result = access_logs_database[:]

    if user_id is not None:
        result = [log for log in result if log["user_id"] == user_id]

    if problem_id is not None:
        result = [log for log in result if log["problem_id"] == problem_id]

    total = len(result)

    if page_size is None:
        return total, result

    if page is None:
        page = 1

    start = (page - 1) * page_size
    end = start + page_size
    return total, result[start:end]


def reset() -> None:
    """
    Reset the access logs database.
    """
    access_logs_database.clear()