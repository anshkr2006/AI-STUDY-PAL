"""Unit tests for the User database model using an isolated in-memory database."""

import pytest
from sqlalchemy.exc import IntegrityError

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.user import User


class IsolatedTestConfig(Config):
    """Test configuration using an isolated in-memory SQLite database."""

    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"


@pytest.fixture()
def app_ctx():
    """Create an isolated application context and fresh database schema per test."""
    app = create_app(IsolatedTestConfig)
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


def test_create_user_normalizes_email_and_sets_timestamps(app_ctx):
    """Creating a User should normalize email, hash password, and populate timestamps."""
    user = User(
        name="  Alice Student  ",
        email="  Alice.Student@Example.COM  ",
        password="StrongPassword!123",
    )
    db.session.add(user)
    db.session.commit()

    saved_user = db.session.get(User, user.id)
    assert saved_user is not None
    assert saved_user.id is not None
    assert saved_user.name == "Alice Student"
    assert saved_user.email == "alice.student@example.com"
    assert saved_user.password_hash != "StrongPassword!123"
    assert saved_user.created_at is not None
    assert saved_user.updated_at is not None
    assert "StrongPassword!123" not in repr(saved_user)
    assert saved_user.password_hash not in repr(saved_user)


def test_duplicate_normalized_email_raises_integrity_error(app_ctx):
    """Inserting two users with the same normalized email should fail."""
    first = User(name="Bob One", email="bob@example.com", password="Password1!")
    db.session.add(first)
    db.session.commit()

    duplicate = User(name="Bob Two", email="  BOB@Example.COM  ", password="Password2!")
    db.session.add(duplicate)

    with pytest.raises(IntegrityError):
        db.session.commit()

    db.session.rollback()


def test_password_hashing_and_verification(app_ctx):
    """User.set_password and check_password should verify passwords securely."""
    user = User(name="Carol", email="carol@example.com")
    user.set_password("CorrectHorseBatteryStaple")
    db.session.add(user)
    db.session.commit()

    assert user.check_password("CorrectHorseBatteryStaple") is True
    assert user.check_password("WrongPassword") is False
    assert user.check_password("") is False

    with pytest.raises(ValueError):
        user.set_password("")


def test_invalid_email_raises_value_error(app_ctx):
    """Blank or whitespace-only emails should be rejected."""
    with pytest.raises(ValueError):
        User(name="Invalid", email="   ", password="Password1!")
