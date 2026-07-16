from typing import Dict, List, Optional, Union
from app.responses import error_response

language_database = {}
"""
k = language_name (str)

v = {
    "name": str,
    "file_ext": str,
    "run_cmd": str,
    
    "compile_cmd": Optional[str],
    "time_limit": float,
    "memory_limit": float,
}    
"""

REQUIRED_FIELDS: List[str] = [
    "name",
    "file_ext",
    "run_cmd",
]

def validate_language_fields(language: Dict):
    for field in REQUIRED_FIELDS:
        if field not in language or language[field] in (None, ""):
            error_response(400, f"missing field: {field}")
    
    if not isinstance(language.get("name"), str):
        error_response(400, "name must be a string")
    if not isinstance(language.get("file_ext"), str):
        error_response(400, "file_ext must be a string")
    if not isinstance(language.get("run_cmd"), str):
        error_response(400, "run_cmd must be a string")
    if language.get("time_limit") is not None and not isinstance(language.get("time_limit"), (int, float)):
        error_response(400, "time_limit must be a number")
    if language.get("memory_limit") is not None and not isinstance(language.get("memory_limit"), (int, float)):
        error_response(400, "memory_limit must be a number")

def create_language(body: Dict) -> Dict:
    name = body.get("name")
    if name in language_database:
        error_response(400, "language already exists")
        
    file_ext = body.get("file_ext")
    run_cmd = body.get("run_cmd")
    compile_cmd = body.get("compile_cmd", None)
    time_limit = body.get("time_limit", None)
    memory_limit = body.get("memory_limit", None)
    
    language_database[name] = {
        "name": name,
        "file_ext": file_ext,
        "run_cmd": run_cmd,
        "compile_cmd": compile_cmd,
        "time_limit": time_limit,
        "memory_limit": memory_limit,
    }
    return {
        "name": name
    }
    
def get_languages() -> List[Dict]:
    return {
        "name": list(language_database.keys())
    }
    
def is_in(language: str) -> bool:
    return language in language_database

def reset():
    language_database.clear()