import os

os.environ.setdefault("DB_ADDR", "localhost")
os.environ.setdefault("DB_USER", "user")
os.environ.setdefault("DB_PASSWORD", "pass")
os.environ.setdefault("DB_PORT", "5432")
os.environ.setdefault("DB_NAME", "userdb")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from user_backend.__main__ import app
from user_backend.db import session as sess
from user_backend.models.base import Base

test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
Base.metadata.create_all(test_engine)
sess.engine = test_engine
sess._session = sessionmaker(bind=test_engine, autocommit=False, autoflush=False)

client = TestClient(app)
USER_URL = "/api/v1/users"

def test_create_user():
    """Создание пользователя"""
    resp = client.post(
        f"{USER_URL}/",
        json={"name": "Prokhor Prokhorov", "age": 30, "male": True},
    )
    assert resp.status_code == 201
    assert isinstance(resp.json(), int)

def test_get_existed_user():
    """Получение существующего пользователя по id"""
    created = client.post(
        f"{USER_URL}/",
        json={"name": "Ivan Ivanov", "age": 25, "male": True},
    )
    user_id = created.json()

    resp = client.get(f"{USER_URL}/{user_id}")
    assert resp.status_code == 200
    assert resp.json() == {
        "id": user_id,
        "name": "Ivan Ivanov",
        "age": 25,
        "male": True,
    }

def test_get_unexisted_user():
    """Получение несуществующего пользователя"""
    resp = client.get(f"{USER_URL}/999999")
    assert resp.status_code == 404
    assert resp.json() == {"detail": "User not found"}

def test_get_users_list():
    """Список пользователей содержит созданного"""
    created = client.post(
        f"{USER_URL}/",
        json={"name": "Petr Petrov", "age": 40, "male": True},
    )
    user_id = created.json()

    resp = client.get(f"{USER_URL}/")
    assert resp.status_code == 200
    assert any(u["id"] == user_id for u in resp.json())

def test_update_user():
    """Обновление пользователя"""
    created = client.post(
        f"{USER_URL}/",
        json={"name": "Old Name", "age": 20, "male": True},
    )
    user_id = created.json()

    resp = client.put(
        f"{USER_URL}/{user_id}",
        json={"name": "New Name", "age": 21, "male": False},
    )
    assert resp.status_code == 204

    resp = client.get(f"{USER_URL}/{user_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["name"] == "New Name"
    assert body["age"] == 21
    assert body["male"] is False

def test_update_unexisted_user():
    """Обновление несуществующего"""
    resp = client.put(f"{USER_URL}/999999", json={"name": "X"})
    assert resp.status_code == 404
    assert resp.json() == {"detail": "User not found"}

def test_delete_user():
    """Удаление пользователя"""
    created = client.post(
        f"{USER_URL}/",
        json={"name": "User for delete", "age": 33, "male": True},
    )
    user_id = created.json()

    resp = client.delete(f"{USER_URL}", params={"user_id": user_id})
    assert resp.status_code == 204

    resp = client.get(f"{USER_URL}/{user_id}")
    assert resp.status_code == 404
    assert resp.json() == {"detail": "User not found"}
