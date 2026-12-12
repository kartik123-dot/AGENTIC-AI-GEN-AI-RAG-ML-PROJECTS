"""STEP 5 - Authentication. Passwords are hashed with bcrypt (salted); only the hash goes to MySQL."""
import re
import bcrypt
import db
from config import BCRYPT_ROUNDS, MAX_FAILED_LOGINS, LOCKOUT_MINUTES

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,30}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Used to keep response time similar when the username does not exist
_DUMMY_HASH = bcrypt.hashpw(b"dummy-password", bcrypt.gensalt(BCRYPT_ROUNDS))


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(BCRYPT_ROUNDS)).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except ValueError:
        return False


def validate_password(password: str):
    """Returns an error message or None if the password is acceptable."""
    if len(password) < 8:
        return "Password must be at least 8 characters."
    if len(password.encode("utf-8")) > 72:
        return "Password must be at most 72 bytes (bcrypt limit)."
    if not re.search(r"[A-Z]", password):
        return "Password needs at least one uppercase letter."
    if not re.search(r"[a-z]", password):
        return "Password needs at least one lowercase letter."
    if not re.search(r"\d", password):
        return "Password needs at least one digit."
    return None


def register_user(username: str, email: str, password: str, confirm: str):
    username, email = (username or "").strip(), (email or "").strip().lower()
    if not USERNAME_RE.match(username):
        return False, "Username: 3-30 characters, letters/numbers/underscore only."
    if not EMAIL_RE.match(email):
        return False, "Please enter a valid email address."
    if password != confirm:
        return False, "Passwords do not match."
    err = validate_password(password or "")
    if err:
        return False, err

    exists = db.fetch_one(
        "SELECT id FROM users WHERE username=%s OR email=%s", (username, email)
    )
    if exists:
        return False, "Username or email is already registered."

    db.execute(
        "INSERT INTO users (username, email, password_hash) VALUES (%s, %s, %s)",
        (username, email, hash_password(password)),
    )
    return True, "Account created. You can log in now."


def login_user(username: str, password: str):
    """Returns (user_dict | None, message)."""
    username = (username or "").strip()
    if not username or not password:
        return None, "Enter username and password."

    user = db.fetch_one(
        "SELECT id, username, email, password_hash, "
        "(locked_until IS NOT NULL AND locked_until > NOW()) AS is_locked "
        "FROM users WHERE username=%s OR email=%s",
        (username, username.lower()),
    )

    if not user:
        bcrypt.checkpw(password.encode("utf-8"), _DUMMY_HASH)  # timing equalisation
        return None, "Invalid username or password."

    if user["is_locked"]:
        return None, f"Account locked after too many attempts. Try again in {LOCKOUT_MINUTES} minutes."

    if not verify_password(password, user["password_hash"]):
        # NOTE: MySQL evaluates SET left-to-right, so the 2nd expression already sees the incremented counter.
        db.execute(
            "UPDATE users SET failed_attempts = failed_attempts + 1, "
            "locked_until = IF(failed_attempts >= %s, DATE_ADD(NOW(), INTERVAL %s MINUTE), locked_until) "
            "WHERE id=%s",
            (MAX_FAILED_LOGINS, LOCKOUT_MINUTES, user["id"]),
        )
        return None, "Invalid username or password."

    db.execute(
        "UPDATE users SET failed_attempts=0, locked_until=NULL, last_login=NOW() WHERE id=%s",
        (user["id"],),
    )
    return {"id": user["id"], "username": user["username"], "email": user["email"]}, "Login successful."
