import unittest
from unittest.mock import patch

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from pymysql.err import OperationalError as MySQLError
from sqlalchemy.exc import OperationalError, TimeoutError as DatabaseTimeoutError

from app.core import database
from app.api.v1.endpoints import auth, health


class FakeSession:
    def __init__(self, error=None):
        self.error = error
        self.closed = False
        self.rolled_back = False

    def query(self, *args):
        return self

    def filter(self, *args):
        return self

    def first(self):
        if self.error:
            raise self.error
        return None

    def execute(self, *args):
        if self.error:
            raise self.error

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


def mysql_error(code=2003):
    return OperationalError(None, None, MySQLError(code, "test database failure"))


class DatabaseErrorTests(unittest.TestCase):
    def request(self, session, path, **kwargs):
        app = FastAPI()
        app.include_router(auth.router, prefix="/api/v1/auth")
        app.include_router(health.router, prefix="/api/v1/health")
        with patch.object(database, "SessionLocal", return_value=session):
            with TestClient(app) as client:
                return client.request(**kwargs, url=path)

    def test_login_connection_failure_returns_503_and_closes_session(self):
        session = FakeSession(mysql_error())
        response = self.request(session, "/api/v1/auth/login", method="POST",
                                json={"email": "learner@example.com", "password": "password"})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"], database.DATABASE_UNAVAILABLE_MESSAGE)
        self.assertNotIn("test database failure", response.text)
        self.assertTrue(session.rolled_back)
        self.assertTrue(session.closed)

    def test_database_health_has_consistent_connection_failure_response(self):
        session = FakeSession(mysql_error())
        response = self.request(session, "/api/v1/health/db", method="GET")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"], database.DATABASE_UNAVAILABLE_MESSAGE)
        self.assertTrue(session.closed)

    def test_wrong_credentials_remain_401(self):
        session = FakeSession()
        response = self.request(session, "/api/v1/auth/login", method="POST",
                                json={"email": "learner@example.com", "password": "wrong"})
        self.assertEqual(response.status_code, 401)
        self.assertTrue(session.closed)

    def test_pool_timeout_returns_503(self):
        session = FakeSession(DatabaseTimeoutError("pool exhausted"))
        response = self.request(session, "/api/v1/auth/login", method="POST",
                                json={"email": "learner@example.com", "password": "password"})
        self.assertEqual(response.status_code, 503)
        self.assertTrue(session.closed)

    def test_sql_error_is_not_mislabeled_as_connectivity_failure(self):
        session = FakeSession()
        with patch.object(database, "SessionLocal", return_value=session):
            dependency = database.get_db()
            next(dependency)
            with self.assertRaises(OperationalError):
                dependency.throw(mysql_error(1064))
        self.assertTrue(session.closed)


if __name__ == "__main__":
    unittest.main()
