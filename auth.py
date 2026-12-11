
import sqlite3
import secrets
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field, ConfigDict
from pwdlib import PasswordHash

router = APIRouter()
password_hash = PasswordHash.recommended()

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "candidates.db"


# =====================================================
# REQUEST MODELS
# =====================================================

class RegisterData(BaseModel):

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginData(BaseModel):

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ProfileUpdateData(BaseModel):

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=2, max_length=100)
    email: EmailStr | None = None


class ChangePasswordData(BaseModel):

    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


# =====================================================
# DATABASE SETUP
# =====================================================

def create_users_table():

    with sqlite3.connect(DB_PATH) as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (

                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP

            )
        """)


create_users_table()


# =====================================================
# HELPER FUNCTIONS
# =====================================================

def get_logged_in_user(request: Request):

    user = request.session.get("user")

    if not isinstance(user, dict):

        raise HTTPException(
            status_code=401,
            detail="Please login first."
        )

    user_id = user.get("id")

    if not isinstance(user_id, int) or user_id <= 0:

        request.session.clear()

        raise HTTPException(
            status_code=401,
            detail="Invalid session. Please login again."
        )

    with sqlite3.connect(DB_PATH) as conn:

        conn.row_factory = sqlite3.Row

        db_user = conn.execute(
            """
            SELECT id, name, email
            FROM users
            WHERE id = ?
            """,
            (user_id,)
        ).fetchone()

    if db_user is None:

        request.session.clear()

        raise HTTPException(
            status_code=401,
            detail="User account not found. Please login again."
        )

    return dict(db_user)


def set_user_session(request: Request, user: dict):

    request.session.clear()

    request.session["user"] = {
        "id": user["id"],
        "name": user["name"],
        "email": user["email"]
    }


# =====================================================
# REGISTER
# =====================================================

@router.post("/register")
def register_user(data: RegisterData):

    name = data.name.strip()
    email = str(data.email).strip().lower()

    if len(name) < 2:

        raise HTTPException(
            status_code=400,
            detail="Name must contain at least 2 characters."
        )

    hashed_password = password_hash.hash(data.password)

    try:

        with sqlite3.connect(DB_PATH) as conn:

            conn.execute(
                """
                INSERT INTO users (
                    name,
                    email,
                    password_hash
                )
                VALUES (?, ?, ?)
                """,
                (name, email, hashed_password)
            )

    except sqlite3.IntegrityError:

        raise HTTPException(
            status_code=409,
            detail="This email is already registered."
        )

    return {
        "success": True,
        "message": "Registration successful!",
        "name": name,
        "email": email
    }


# =====================================================
# LOGIN
# =====================================================

@router.post("/login-user")
def login_user(data: LoginData, request: Request):

    email = str(data.email).strip().lower()

    with sqlite3.connect(DB_PATH) as conn:

        conn.row_factory = sqlite3.Row

        user = conn.execute(
            """
            SELECT
                id,
                name,
                email,
                password_hash

            FROM users

            WHERE email = ?
            """,
            (email,)
        ).fetchone()

    if user is None:

        raise HTTPException(
            status_code=401,
            detail="Invalid email or password."
        )

    if not password_hash.verify(
        data.password,
        user["password_hash"]
    ):

        raise HTTPException(
            status_code=401,
            detail="Invalid email or password."
        )

    set_user_session(request, dict(user))

    return {
        "success": True,
        "message": "Login successful!",
        "name": user["name"],
        "email": user["email"]
    }


# =====================================================
# CURRENT USER
# =====================================================

@router.get("/current-user")
def current_user(request: Request):

    user = get_logged_in_user(request)

    request.session["user"] = user

    return {
        "success": True,
        "logged_in": True,
        "user": user
    }


# =====================================================
# GET PROFILE
# =====================================================

@router.get("/profile")
def get_profile(request: Request):

    user = get_logged_in_user(request)

    return {
        "success": True,
        "profile": user
    }


# =====================================================
# UPDATE PROFILE
# =====================================================

@router.patch("/profile")
def update_profile(
    data: ProfileUpdateData,
    request: Request
):

    user = get_logged_in_user(request)

    updates = data.model_dump(exclude_unset=True)

    if not updates:

        raise HTTPException(
            status_code=400,
            detail="Please provide profile information to update."
        )

    name = updates.get("name", user["name"])

    email = str(
        updates.get("email", user["email"])
    ).strip().lower()

    if name is None or len(name.strip()) < 2:

        raise HTTPException(
            status_code=400,
            detail="Name must contain at least 2 characters."
        )

    name = name.strip()

    try:

        with sqlite3.connect(DB_PATH) as conn:

            cursor = conn.execute(
                """
                UPDATE users

                SET name = ?, email = ?

                WHERE id = ?
                """,
                (name, email, user["id"])
            )

            if cursor.rowcount == 0:

                raise HTTPException(
                    status_code=404,
                    detail="User account not found."
                )

    except sqlite3.IntegrityError:

        raise HTTPException(
            status_code=409,
            detail="This email is already registered."
        )

    updated_user = {
        "id": user["id"],
        "name": name,
        "email": email
    }

    request.session["user"] = updated_user

    return {
        "success": True,
        "message": "Profile updated successfully.",
        "profile": updated_user
    }


# =====================================================
# CHANGE PASSWORD
# =====================================================

@router.post("/change-password")
def change_password(
    data: ChangePasswordData,
    request: Request
):

    user = get_logged_in_user(request)

    if data.current_password == data.new_password:

        raise HTTPException(
            status_code=400,
            detail="New password must be different from current password."
        )

    with sqlite3.connect(DB_PATH) as conn:

        conn.row_factory = sqlite3.Row

        db_user = conn.execute(
            """
            SELECT password_hash

            FROM users

            WHERE id = ?
            """,
            (user["id"],)
        ).fetchone()

        if db_user is None:

            raise HTTPException(
                status_code=404,
                detail="User account not found."
            )

        if not password_hash.verify(
            data.current_password,
            db_user["password_hash"]
        ):

            raise HTTPException(
                status_code=400,
                detail="Current password is incorrect."
            )

        new_hash = password_hash.hash(
            data.new_password
        )

        conn.execute(
            """
            UPDATE users

            SET password_hash = ?

            WHERE id = ?
            """,
            (new_hash, user["id"])
        )

    # Password change ke baad current session invalidate karo.
    request.session.clear()

    return {
        "success": True,
        "message": "Password changed successfully. Please login again."
    }


# =====================================================
# LOGOUT
# =====================================================

@router.post("/logout")
def logout_user(request: Request):

    request.session.clear()

    return {
        "success": True,
        "message": "Logout successful!"
    }
