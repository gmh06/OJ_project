from datetime import datetime
from typing import Dict, List, Optional, Tuple

from fastapi import Request
from app.responses import error_response

from app.auth import hash, verify

users_database: Dict[int, Dict] = {}
"""
k = user_id (int)

v = {
    "user_id": int,
    "username": str,
    "password": str,  # hashed password
    "salt": str,        # salt for password hashing
    "role": str,        # "user" | "admin" | "banned"
    "join_time": str,   # "YYYY-MM-DD"
    "submit_count": int,
    "resolve_count": int,
   }
"""

_user_counter = 0




def _next_user_id() -> int:
    """Generate the next auto-increment user id."""
    global _user_counter
    _user_counter += 1
    return _user_counter


def create_user(username: str, password: str, role: str = "user") -> Optional[Dict]:
    """
    Create a new user and save it into the database.

    Args:
        username (str): The username of the new user.
        password (str): The plaintext password of the new user.
        role (str, optional): The role of the new user. Defaults to "user".

    Returns:
        Optional[Dict]: The created user record if successful,
                        None if the username is already taken.
    """
    if find_user_by_name(username) is not None:
        error_response(400, "username already exists")

    user_id = _next_user_id()

    salt, password_hash = hash(password)

    user = {
        "user_id": user_id,
        "username": username,
        "password": password_hash,
        "salt": salt,
        "role": role,
        "join_time": datetime.now().strftime("%Y-%m-%d"),
        "submit_count": 0,
        "resolve_count": 0,
    }

    users_database[user_id] = user
    return user



def find_user_by_name(username: str) -> Optional[Dict]:
    """
    Find a user by their username.

    Args:
        username (str): The username to search for.

    Returns:
        Optional[Dict]: The user data if found, otherwise None.
    """
    for user in users_database.values():
        if user["username"] == username:
            return user

    return None


# init an admin user
create_user("admin", "admintestpassword", role="admin")

def verify_user(username: str, password: str) -> Optional[Dict]:
    """
    Verify a user's credentials.

    Args:
        username (str): The username of the user to verify.
        password (str): The password to verify.

    Returns:
        Optional[Dict]: The user data if the credentials are valid, otherwise None.
    """
    user = find_user_by_name(username)

    if user is None:
        return None

    # Verify using salt (support both old format and new format)
    if "salt" in user and user["salt"]:
        if not verify(password, user["salt"], user["password"]):
            return None
    else:
        # Fallback for old format (unsalted hash)
        if user["password"] != hash(password)[1]:
            return None

    return user


def get_user_by_id(user_id: int) -> Optional[Dict]:
    """
    Get a user by their user ID.

    Args:
        user_id (int): The user ID to search for.

    Returns:
        Optional[Dict]: The user data if found, otherwise None.
    """
    return users_database.get(user_id, None)


def get_current_user(request: Request) -> Dict:
    """
    FastAPI dependency: retrieve the current logged-in user from session.

    Args:
        request (Request): The request object.

    Raises:
        HTTPException(401): if the user is not logged in / session invalid.
        HTTPException(403): if the logged-in user has been banned.

    Returns:
        Dict: The current user's data.
    """
    user_id = request.session.get("user_id")
    if user_id is None:
        error_response(401, "unauthorized")

    user = users_database.get(user_id)
    if user is None:
        error_response(401, "unauthorized")

    if user["role"] == "banned":
        error_response(403, "user is banned")

    return user


def require_admin(request: Request) -> Dict:
    """
    FastAPI dependency: retrieve the current user and ensure they are an admin.

    Args:
        request (Request): The request object.

    Raises:
        HTTPException(401): if the user is not logged in.
        HTTPException(403): if the user is not an admin (or is banned).

    Returns:
        Dict: The current admin user's data.
    """
    user = get_current_user(request)
    if user["role"] != "admin":
        error_response(403, "forbidden")
    return user


def is_login(request: Request) -> bool:
    """
    Check if the user is logged in (does not raise).

    Args:
        request (Request): The request object.

    Returns:
        bool: True if a valid session exists, False otherwise.
    """
    user_id = request.session.get("user_id")
    return user_id is not None and user_id in users_database


def is_admin(request: Request) -> bool:
    """
    Check whether the request is from an admin (does not raise).

    Args:
        request (Request): The request object.

    Returns:
        bool: True if the request is from an admin, False otherwise.
    """
    user_id = request.session.get("user_id")
    if user_id is None:
        return False
    user = users_database.get(user_id)
    return user is not None and user["role"] == "admin"


def update_user_role(user_id: int, new_role: str) -> bool:
    """
    Update the role of a user.

    Args:
        user_id (int): The user ID of the user to update.
        new_role (str): The new role to assign to the user.

    Returns:
        bool: True if the role was updated successfully, False if the user does not exist.
    """
    if user_id not in users_database:
        return False

    users_database[user_id]["role"] = new_role
    return True


def get_all_users(page: Optional[int] = None, page_size: Optional[int] = None) -> Tuple[int, List[Dict]]:
    """
    Get all users, optionally paginated.

    Args:
        page (Optional[int]): 1-based page number. If None, no pagination is applied.
        page_size (Optional[int]): Number of items per page.

    Returns:
        Tuple[int, List[Dict]]: (total user count, users on the requested page).
    """
    all_users = sorted(users_database.values(), key=lambda u: u["user_id"])
    total = len(all_users)

    if page_size is None:
        return total, all_users

    if page is None:
        page = 1

    start = (page - 1) * page_size
    end = start + page_size
    return total, all_users[start:end]


def increment_submit_count(user_id: int) -> None:
    """Increment a user's submission counter."""
    if user_id in users_database:
        users_database[user_id]["submit_count"] += 1


def increment_resolve_count(user_id: int) -> None:
    """Increment a user's resolved-problem counter."""
    if user_id in users_database:
        users_database[user_id]["resolve_count"] += 1


def to_public_dict(user: Dict) -> Dict:
    """
    Strip sensitive fields (e.g. password hash) from a user record
    before returning it via the API.

    Args:
        user (Dict): The raw internal user record.

    Returns:
        Dict: A sanitized dict safe to return to API clients.
    """
    return {
        "user_id": user["user_id"],
        "username": user["username"],
        "join_time": user["join_time"],
        "role": user["role"],
        "submit_count": user["submit_count"],
        "resolve_count": user["resolve_count"],
    }


def reset() -> None:
    """
    Clear all users from the database. Used by the system reset API.
    """
    global _user_counter
    _user_counter = 0
    users_database.clear()
    create_user("admin", "admintestpassword", role="admin")


def import_users(user_list: List[Dict]) -> int:
    """
    Import users from a list of user dictionaries.
    
    Args:
        user_list (List[Dict]): List of user data to import.
        
    Returns:
        int: Number of users imported.
        
    Raises:
        HTTPException: If user data is invalid.
    """
    global _user_counter
    
    required_fields = ["user_id", "username", "password", "role"]
    
    for user in user_list:
        # Validate required fields
        if not isinstance(user, dict):
            error_response(400, "invalid user data format")
        
        for field in required_fields:
            if field not in user:
                error_response(400, f"missing field in user data: {field}")
        
        user_id = user["user_id"]
        if not isinstance(user_id, int):
            try:
                user_id = int(user_id)
            except ValueError:
                error_response(400, "invalid user_id")
        if user_id <= 0:
            error_response(400, "invalid user_id")
        
        # Update counter if needed
        if user_id > _user_counter:
            _user_counter = user_id
        
        # Ensure user has required fields for new format
        if "salt" not in user:
            user["salt"] = ""
        if "join_time" not in user:
            user["join_time"] = datetime.now().strftime("%Y-%m-%d")
        if "submit_count" not in user:
            user["submit_count"] = 0
        if "resolve_count" not in user:
            user["resolve_count"] = 0
        
        users_database[user_id] = user