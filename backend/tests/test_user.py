"""Тесты из лабораторной №4, адаптированные для backend из лабораторной №6.

Разместить в backend/tests/test_user.py. Запуск из backend:
    python -m pytest tests/test_user.py -v

Помимо зависимостей приложения нужны pytest, httpx и psycopg[binary].
Последний нужен при импорте приложения с SQLAlchemy 2.1; сами тесты используют
SQLite в памяти и не подключаются к PostgreSQL.
"""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool


# Для структуры src/user_backend без отдельного pytest.ini.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

USER_URL = "/api/v1/users"

users = [
    {"id": 1, "name": "Ivan Ivanov", "age": 25, "male": True},
    {"id": 2, "name": "Petr Petrov", "age": 30, "male": True},
]


@pytest.fixture
def client(monkeypatch):
    """Чистая тестовая БД с двумя пользователями перед каждым тестом."""
    for key, value in {
        "DB_ADDR": "localhost",
        "DB_PORT": "5432",
        "DB_USER": "test",
        "DB_PASSWORD": "test",
        "DB_NAME": "test",
    }.items():
        monkeypatch.setenv(key, value)

    from user_backend.__main__ import app
    from user_backend.db import session as db_session
    from user_backend.models.base import Base
    from user_backend.models.user import User

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    test_session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    monkeypatch.setattr(db_session, "engine", engine)
    monkeypatch.setattr(db_session, "_session", test_session)

    try:
        Base.metadata.create_all(engine)
        with test_session() as db:
            db.add_all([User(**data) for data in users])
            db.commit()

        with TestClient(app) as test_client:
            yield test_client
    finally:
        engine.dispose()


def test_get_existed_user(client):
    """Получение существующего пользователя: теперь по id вместо email."""
    response = client.get(f"{USER_URL}/{users[0]['id']}")
    assert response.status_code == 200
    assert response.json() == users[0]


def test_get_unexisted_user(client):
    """Получение несуществующего пользователя."""
    response = client.get(f"{USER_URL}/999999")
    assert response.status_code == 404
    assert response.json() == {"detail": "User not found"}


def test_create_user(client):
    """Создание пользователя с полями текущего API."""
    response = client.post(
        f"{USER_URL}/",
        json={"name": "Prokhor Prokhorov", "age": 20, "male": True},
    )
    assert response.status_code == 201
    assert type(response.json()) is int
    assert response.json() not in [user["id"] for user in users]


def test_create_user_with_invalid_data(client):
    """Создание без обязательного возраста возвращает ошибку валидации.

    Заменяет проверку занятого email из лабораторной №4: поля email
    и ограничения его уникальности в текущем API нет.
    """
    response = client.post(f"{USER_URL}/", json={"name": "Ivan Ivanov"})
    assert response.status_code == 422
    assert any(error["loc"] == ["body", "age"] for error in response.json()["detail"])


def test_get_users_list(client):
    """Получение списка пользователей."""
    response = client.get(f"{USER_URL}/")
    assert response.status_code == 200
    assert sorted(response.json(), key=lambda user: user["id"]) == users


def test_update_user_name(client):
    """Изменение имени: PUT по id, успешный ответ 204 без тела."""
    response = client.put(
        f"{USER_URL}/{users[0]['id']}",
        json={"name": "Ivan Petrov"},
    )
    assert response.status_code == 204
    assert response.content == b""

    response = client.get(f"{USER_URL}/{users[0]['id']}")
    assert response.status_code == 200
    assert response.json() == {**users[0], "name": "Ivan Petrov"}


def test_delete_user(client):
    """Создание и удаление пользователя, затем проверка его отсутствия."""
    response = client.post(
        f"{USER_URL}/",
        json={"name": "User for delete", "age": 18, "male": False},
    )
    assert response.status_code == 201
    user_id = response.json()
    assert type(user_id) is int

    response = client.delete(USER_URL, params={"user_id": user_id})
    assert response.status_code == 204
    assert response.content == b""

    response = client.get(f"{USER_URL}/{user_id}")
    assert response.status_code == 404
    assert response.json() == {"detail": "User not found"}
