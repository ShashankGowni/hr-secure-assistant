import unittest
from unittest.mock import patch

import tests.support  # noqa: F401 - installs offline stubs before app imports
from app.core.security import hash_password
from tests.support import build_test_environment


class AuthTests(unittest.TestCase):
    def setUp(self):
        self.client, self.db, self.tokens, self.users = build_test_environment()

    def tearDown(self):
        self.db.close()

    def _auth(self, key):
        return {"Authorization": f"Bearer {self.tokens[key]}"}

    def test_registration_requires_hr(self):
        resp = self.client.post(
            "/auth/register",
            json={
                "employee_id": "NEW-1",
                "name": "New Employee",
                "email": "new@example.com",
                "password": "strongpassword123",
                "role_id": self.users["india_hr"].role_id,
                "country": "INDIA",
            },
        )
        self.assertEqual(resp.status_code, 401)

    def test_hr_can_register_employee_and_duplicates_rejected(self):
        payload = {
            "employee_id": "NEW-1",
            "name": "New Employee",
            "email": "New@Example.com",
            "password": "strongpassword123",
            "role_id": self.users["india_employee"].role_id,
            "country": "india",
        }
        resp = self.client.post("/auth/register", json=payload, headers=self._auth("india_hr"))
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.json()["email"], "new@example.com")
        self.assertEqual(resp.json()["country"], "INDIA")

        dup = self.client.post("/auth/register", json=payload, headers=self._auth("india_hr"))
        self.assertEqual(dup.status_code, 409)

    def test_registration_validation(self):
        base = {
            "employee_id": "NEW-2",
            "name": "New Employee",
            "email": "new2@example.com",
            "password": "strongpassword123",
            "role_id": self.users["india_employee"].role_id,
            "country": "INDIA",
        }
        short_pw = self.client.post(
            "/auth/register", json={**base, "password": "short"}, headers=self._auth("india_hr")
        )
        self.assertEqual(short_pw.status_code, 400)
        bad_role = self.client.post(
            "/auth/register", json={**base, "role_id": 9999}, headers=self._auth("india_hr")
        )
        self.assertEqual(bad_role.status_code, 400)

    def test_login_and_me(self):
        user = self.users["india_employee"]
        user.password_hash = hash_password("correct horse battery")
        self.db.commit()

        ok = self.client.post(
            "/auth/login", data={"username": "INDIA.EMP@EXAMPLE.COM", "password": "correct horse battery"}
        )
        self.assertEqual(ok.status_code, 200)
        token = ok.json()["access_token"]
        me = self.client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["email"], user.email)

        bad = self.client.post(
            "/auth/login", data={"username": user.email, "password": "wrong"}
        )
        self.assertEqual(bad.status_code, 401)

    def test_inactive_user_cannot_login_or_use_token(self):
        user = self.users["india_manager"]
        user.password_hash = hash_password("password123")
        user.is_active = False
        self.db.commit()
        self.assertEqual(
            self.client.post("/auth/login", data={"username": user.email, "password": "password123"}).status_code,
            401,
        )
        self.assertEqual(
            self.client.get("/auth/me", headers=self._auth("india_manager")).status_code,
            401,
        )

    def test_invalid_token_rejected(self):
        resp = self.client.get("/auth/me", headers={"Authorization": "Bearer not-a-real-token"})
        self.assertEqual(resp.status_code, 401)

    def test_hr_dashboard_role_check(self):
        self.assertEqual(
            self.client.get("/auth/hr-dashboard", headers=self._auth("india_hr")).status_code,
            200,
        )
        self.assertEqual(
            self.client.get("/auth/hr-dashboard", headers=self._auth("india_employee")).status_code,
            403,
        )
        self.assertEqual(
            self.client.get("/auth/hr-dashboard", headers=self._auth("india_manager")).status_code,
            403,
        )


if __name__ == "__main__":
    unittest.main()
