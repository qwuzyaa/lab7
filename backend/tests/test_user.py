import importlib
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

USER_URL = "/api/v1/users"
users = [
    {"id": 1, "name": "Ivan Ivanov", "age": 25, "male": True},
    {"id": 2, "name": "Petr Petrov", "age": 30, "male": True},
]

def make_user(data):
    from user_backend.models.user import User

    return User(**data)

def assert_user_query(query, user_id=None):
    """Проверяем, какую сущность и какой id запросил обработчик."""
    from user_backend.models.user import User

    expected = select(User)
    if user_id is not None:
        expected = expected.where(User.id == user_id)
    assert query.compare(expected)

@pytest.fixture
def db():
    """Новая подмена сессии для каждого теста."""
    session = MagicMock(spec=Session)

    def assign_id():
        # Имитируем выдачу id при flush, не подменяя обработчик создания.
        session.add.call_args.args[0].id = 3

    session.flush.side_effect = assign_id
    return session

@pytest.fixture
def client(monkeypatch, db):
    # Настройки требуются при импорте приложения. Подключения к БД не будет.
    for key, value in {
        "DB_ADDR": "localhost",
        "DB_PORT": "5432",
        "DB_USER": "test",
        "DB_PASSWORD": "test",
        "DB_NAME": "test",
    }.items():
        monkeypatch.setenv(key, value)

    from user_backend.__main__ import app

    user_router = importlib.import_module("user_backend.routers.user")
    database = MagicMock()
    database.return_value.__enter__.return_value = db
    database.return_value.__exit__.return_value = False
    # Подменяем зависимость в месте её использования, исходный файл не меняем.
    monkeypatch.setattr(user_router, "Database", database)

    with TestClient(app) as test_client:
        yield test_client

def test_get_existed_user(client, db):
    """Получение существующего пользователя по id вместо email."""
    db.execute.return_value.first.return_value = make_user(users[0])

    response = client.get(f"{USER_URL}/{users[0]['id']}")
    assert response.status_code == 200
    assert response.json() == users[0]
    db.execute.assert_called_once()
    assert_user_query(db.execute.call_args.args[0], users[0]["id"])

def test_get_unexisted_user(client, db):
    """Получение несуществующего пользователя."""
    db.execute.return_value.first.return_value = None

    response = client.get(f"{USER_URL}/999999")
    assert response.status_code == 404
    assert response.json() == {"detail": "User not found"}
    db.execute.assert_called_once()
    assert_user_query(db.execute.call_args.args[0], 999999)

def test_create_user(client, db):
    """Создание пользователя с полями текущего API."""
    data = {"name": "Prokhor Prokhorov", "age": 20, "male": True}

    response = client.post(f"{USER_URL}/", json=data)
    assert response.status_code == 201
    assert type(response.json()) is int
    assert response.json() == 3

    db.add.assert_called_once()
    created = db.add.call_args.args[0]
    assert {"name": created.name, "age": created.age, "male": created.male} == data
    db.flush.assert_called_once_with()
    db.commit.assert_called_once_with()

def test_create_user_with_invalid_data(client, db):
    """Вместо конфликта email проверяем обязательный возраст.

    Поля email и ограничения его уникальности в новом API нет.
    """
    response = client.post(f"{USER_URL}/", json={"name": "Ivan Ivanov"})
    assert
response.status_code == 422
    assert any(error["loc"] == ["body", "age"] for error in response.json()["detail"])
    db.add.assert_not_called()
    db.flush.assert_not_called()
    db.commit.assert_not_called()

def test_get_users_list(client, db):
    """Получение списка пользователей."""
    db.execute.return_value.all.return_value = [make_user(data) for data in users]

    response = client.get(f"{USER_URL}/")
    assert response.status_code == 200
    assert sorted(response.json(), key=lambda user: user["id"]) == users
    db.execute.assert_called_once()
    assert_user_query(db.execute.call_args.args[0])

def test_update_user_name(client, db):
    """Изменение имени через PUT и получение изменённого пользователя."""
    user = make_user(users[0])
    db.execute.return_value.first.return_value = user

    response = client.put(
        f"{USER_URL}/{user.id}", json={"name": "Ivan Petrov"},
    )
    assert response.status_code == 204
    assert response.content == b""
    assert user.name == "Ivan Petrov"
    assert user.age == users[0]["age"]
    assert user.male == users[0]["male"]
    db.commit.assert_called_once_with()

    response = client.get(f"{USER_URL}/{user.id}")
    assert response.status_code == 200
    assert response.json() == {**users[0], "name": "Ivan Petrov"}
    assert db.execute.call_count == 2
    for query_call in db.execute.call_args_list:
        assert_user_query(query_call.args[0], user.id)

def test_delete_user(client, db):
    """Запрос удаления и ответ 404, когда зависимость сообщает об отсутствии."""
    response = client.post(
        f"{USER_URL}/",
        json={"name": "User for delete", "age": 18, "male": False},
    )
    assert response.status_code == 201
    user_id = response.json()
    assert type(user_id) is int

    created = db.add.call_args.args[0]
    db.scalars.return_value.first.return_value = created
    response = client.delete(USER_URL, params={"user_id": user_id})
    assert response.status_code == 204
    assert response.content == b""
    db.scalars.assert_called_once()
    assert_user_query(db.scalars.call_args.args[0], user_id)
    db.delete.assert_called_once_with(created)
    assert db.commit.call_count == 2

    db.execute.return_value.first.return_value = None
    response = client.get(f"{USER_URL}/{user_id}")
    assert response.status_code == 404
    assert response.json() == {"detail": "User not found"}
    db.execute.assert_called_once()
    assert_user_query(db.execute.call_args.args[0], user_id)
