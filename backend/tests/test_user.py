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

from user_backend.__main__ import app  # если файл называется main.py — замени на .main
from user_backend import models  # регистрирует таблицы в metadata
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

@pytest.fixture(autouse=True)
def patch_scalar():
    original_scalar = Session.scalar

    def fixed_scalar(self, statement, *args, **kwargs):
        return self.scalars(statement, *args, **kwargs).first()

    Session.scalar = fixed_scalar
    yield
    Session.scalar = original_scalar

def test_get_existed_user():
    """Получение существующего пользователя"""
    response = client.post(
        f"{USER_URL}/",
        json={'name': 'Ivan Ivanov', 'age': 30, 'male': True},
    )
    assert response.status_code == 201
    user_id = response.json()

    response = client.get(f"{USER_URL}/{user_id}")
    assert response.status_code == 200
    data = response.json()
    assert data['id'] == user_id
    assert data['name'] == 'Ivan Ivanov'
    assert data['age'] == 30
    assert data['male'] is True

def test_get_unexisted_user():
    """Получение несуществующего пользователя"""
    response = client.get(f"{USER_URL}/999999")
    assert response.status_code == 404
    assert response.json() == {'detail': 'User not found'}

def test_create_user_with_valid_data():
    """Создание пользователя с корректными данными"""
    response = client.post(
        f"{USER_URL}/",
        json={'name': 'Prokhor Prokhorov', 'age': 25, 'male': True},
    )
    assert response.status_code == 201
    assert isinstance(response.json(), int)

def test_update_user_name():
    """Изменение данных пользователя"""
    response = client.post(
        f"{USER_URL}/",
        json={'name': 'Ivan Ivanov', 'age': 30, 'male': True},
    )
    user_id = response.json()

    response = client.put(
        f"{USER_URL}/{user_id}",
        json={'name': 'Ivan Petrov', 'age': 31, 'male': False},
    )
    assert response.status_code == 204

    response = client.get(f"{USER_URL}/{user_id}")
    assert response.status_code == 200
    data = response.json()
    assert data['name'] == 'Ivan Petrov'
    assert data['age'] == 31
    assert data['male'] is False

def test_delete_user():
    """Удаление пользователя"""
    response = client.post(
        f"{USER_URL}/",
        json={'name': 'User for delete', 'age': 20, 'male': True},
    )
    user_id = response.json()

    response = client.delete(f"{USER_URL}", params={'user_id': user_id})
    assert response.status_code == 204

    response = client.get(f"{USER_URL}/{user_id}")
    assert response.status_code == 404
    assert response.json() == {'detail': 'User not found'}

def test_get_all_users():
    """Получение списка пользователей"""
    response = client.get(f"{USER_URL}/")
    assert response.status_code == 200
    assert isinstance(response.json(), list)
