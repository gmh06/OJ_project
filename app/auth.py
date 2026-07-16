from hashlib import sha256

def hash(password: str) -> str:
    """
    Hash a password using SHA-256,
    Return the hexadecimal hash number.

    Args:
        password (str): The password to be hashed.

    Returns:
        str: The SHA-256 hash of the password.
    """
    return sha256(password.encode()).hexdigest()