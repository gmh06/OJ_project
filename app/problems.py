import json
import os
from typing import Dict, List, Optional
from app.responses import error_response

problem_database = {}
"""
k = problem_id

v = {
    "id": str,
    "title": str,
    "description": str,
    "input_description": str,
    "output_description": str,
    "samples": list[dict{"input", "output"}],
    "constraints": str,
    "testcases": list[dict{"input", "output"}],

    "hint": Optional[str]
    "source": Optional[str]
    "tags": Optional[list[str]]
    "time_limit": Optional[float]
    "memory_limit": Optional[float]
    "author": Optional[str]
    "difficulty": Optional[str]
    "public_cases": Optional[bool]
    }
"""

# Required fields
REQUIRED_FIELDS: List[str] = [
    "id",
    "title",
    "description",
    "input_description",
    "output_description",
    "samples",
    "constraints",
    "testcases",
]

# Optional fields
OPTIONAL_FIELD_DEFAULTS: Dict[str, object] = {
    "hint": "",
    "source": "",
    "tags": [],
    "time_limit": None,
    "memory_limit": None,
    "author": "",
    "difficulty": "",
    "public_cases": False,
}


def validate_problem_fields(problem: Dict):
    """
    Validate that a problem dict contains all required fields
    with reasonable types.

    Args:
        problem (Dict): The problem data to validate.

    Raises:
        HTTPException: If any required field is missing or has an invalid type.
    """
    if not isinstance(problem, dict):
        error_response(400, "invalid problem payload")

    for field in REQUIRED_FIELDS:
        if field not in problem or problem[field] in (None, ""):
            error_response(400, f"missing field: {field}")

    if not isinstance(problem.get("id"), str):
        error_response(400, "id must be a string")
    if not isinstance(problem.get("samples"), list):
        error_response(400, "samples must be a list")
    if not isinstance(problem.get("testcases"), list):
        error_response(400, "testcases must be a list")


def fill_default_fields(problem: Dict) -> Dict:
    """
    Fill optional fields with their default values if missing.

    Args:
        problem (Dict): The problem data to fill defaults into.

    Returns:
        Dict: The problem data with defaults filled in (same object).
    """
    for field, default in OPTIONAL_FIELD_DEFAULTS.items():
        if field not in problem or problem[field] is None:
            problem[field] = default.copy() if isinstance(default, list) else default
    return problem


def create_problem(problem: Dict):
    """
    Put a new problem into database.

    Args:
        problem (Dict): The problem data to be added to the database.

    Returns:
        bool: True if the problem was added successfully,
              False if the problem already exists or error.
    """
    if problem["id"] in problem_database:
        return False

    fill_default_fields(problem)

    problem_database[problem["id"]] = problem
    return True


def get_problems():
    """
    Get all problems from the database (brief info only).

    Returns:
        List[Dict]: A list of {id, title} dicts for all problems.
    """
    return [{"id": p["id"], "title": p["title"]} for p in problem_database.values()]


def get_problem(problem_id: str):
    """
    Get a specific problem from the database.

    Args:
        problem_id (str): The ID of the problem to retrieve.

    Returns:
        Dict: The problem data if found, otherwise None.
    """
    problem = problem_database.get(problem_id, None)
    if problem is None:
        return None
    fill_default_fields(problem)
    return problem


def delete_problem(problem_id: str):
    """
    Delete a specific problem from the database.

    Args:
        problem_id (str): The ID of the problem to delete.

    Returns:
        bool: True if the problem was deleted successfully,
              False if the problem does not exist or error.
    """
    if problem_id in problem_database:
        del problem_database[problem_id]
        return True
    else:
        return False


def reset():
    """
    Clear all problems from memory and disk. Used by the system reset API.
    """
    problem_database.clear()


def import_problems(problem_list: List[Dict]) -> int:
    """
    Import problems from a list of problem dictionaries.
    
    Args:
        problem_list (List[Dict]): List of problem data to import.
        
    Returns:
        int: Number of problems imported.
        
    Raises:
        HTTPException: If problem data is invalid.
    """    
    problem_database.clear()
    
    for problem in problem_list:
        # Validate required fields
        if not isinstance(problem, dict):
            error_response(400, "invalid problem data format")
        
        for field in REQUIRED_FIELDS:
            if field not in problem:
                error_response(400, f"missing field in problem data: {field}")
        
        problem_id = problem["id"]
        if not isinstance(problem_id, str):
            error_response(400, "problem id must be a string")
        
        # Fill optional fields with defaults
        fill_default_fields(problem)
        
        problem_database[problem_id] = problem
