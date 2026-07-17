from hashlib import sha256
import os

def hash(password: str, salt: str = None) -> tuple:
    """
    Hash a password using SHA-256 with salt.
    
    Args:
        password (str): The password to be hashed.
        salt (str): Optional salt. If None, generates a new random salt.
        
    Returns:
        tuple: (salt, hash_value)
    """
    if salt is None:
        salt = os.urandom(16).hex()
    salted_password = password + salt
    hash_value = sha256(salted_password.encode()).hexdigest()
    return (salt, hash_value)

def verify(password: str, salt: str, hash_value: str) -> bool:
    """
    Verify a password against a salt and hash.
    
    Args:
        password (str): The password to verify.
        salt (str): The salt used when hashing.
        hash_value (str): The stored hash value.
        
    Returns:
        bool: True if the password matches, False otherwise.
    """
    _, computed_hash = hash(password, salt)
    return computed_hash == hash_value