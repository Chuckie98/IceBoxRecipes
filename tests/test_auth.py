"""认证接口与页面路由的集成测试。

运行方式（项目根目录）：python -m unittest discover -s tests
"""

import tempfile
import unittest
from pathlib import Path

import auth
from app import create_app

VALID = {"username": "冰box_01", "email": "user@example.com", "password": "password123"}


class AuthTestCase(unittest.TestCase):
    def setUp(self):
        # 每个用例使用独立的临时数据目录，并清空进程内的登录限流记录
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        auth._login_failures.clear()
        self.app = create_app(instance_dir=Path(self._tmp.name))
        self.client = self.app.test_client()

    def register(self, **overrides):
        return self.client.post("/api/register", json={**VALID, **overrides})

    def login(self, account=VALID["username"], password=VALID["password"]):
        return self.client.post("/api/login", json={"account": account, "password": password})

    # ---------- 注册 ----------

    def test_register_returns_user_and_logs_in(self):
        response = self.register()
        self.assertEqual(response.status_code, 201)
        user = response.get_json()["user"]
        self.assertEqual(user["username"], "冰box_01")
        self.assertEqual(user["email"], "user@example.com")
        self.assertNotIn("password_hash", user)
        self.assertEqual(self.client.get("/api/me").get_json()["user"]["id"], user["id"])

    def test_register_normalizes_email_case(self):
        self.register(email="User@Example.com")
        self.assertEqual(self.client.get("/api/me").get_json()["user"]["email"], "user@example.com")

    def test_register_session_cookie_is_protected(self):
        cookie = self.register().headers["Set-Cookie"]
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Lax", cookie)

    def test_register_rejects_duplicate_username(self):
        self.register()
        response = self.register(email="other@example.com")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.get_json()["field"], "username")

    def test_register_rejects_duplicate_email_ignoring_case(self):
        self.register()
        response = self.register(username="another", email="USER@EXAMPLE.COM")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.get_json()["field"], "email")

    def test_register_validation_errors(self):
        cases = [
            ({"username": "a"}, "username"),
            ({"username": "bad name!"}, "username"),
            ({"email": "not-an-email"}, "email"),
            ({"password": "short1"}, "password"),
            ({"password": "allletters"}, "password"),
            ({"password": "12345678"}, "password"),
        ]
        for overrides, field in cases:
            with self.subTest(overrides=overrides):
                response = self.register(**overrides)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.get_json()["field"], field)

    def test_register_requires_json(self):
        response = self.client.post(
            "/api/register", data=VALID, content_type="application/x-www-form-urlencoded"
        )
        self.assertEqual(response.status_code, 400)

    def test_register_rejects_non_object_json_body(self):
        # 请求体是 JSON 但不是对象时，按校验失败返回 400，而不是报 500
        response = self.client.post("/api/register", json=[1])
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.get_json())

    # ---------- 登录 / 退出 ----------

    def test_login_with_username_or_email(self):
        self.register()
        for account in ("冰box_01", "user@example.com", "USER@EXAMPLE.COM"):
            with self.subTest(account=account):
                self.client.post("/api/logout")
                self.assertEqual(self.login(account).status_code, 200)

    def test_login_rejects_wrong_password(self):
        self.register()
        # 注册会自动登录，这里换一个没有 Cookie 的新客户端来验证
        client = self.app.test_client()
        response = client.post(
            "/api/login", json={"account": VALID["username"], "password": "wrongpass1"}
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(client.get("/api/me").status_code, 401)

    def test_login_is_rate_limited_after_repeated_failures(self):
        self.register()
        for _ in range(auth.LOGIN_MAX_FAILS):
            self.assertEqual(self.login(password="wrongpass1").status_code, 401)
        # 连续失败达到上限后，即使密码正确也会被限流
        self.assertEqual(self.login().status_code, 429)

    def test_login_rejects_non_object_json_body(self):
        # 请求体是 JSON 但不是对象时，按校验失败返回 400，而不是报 500
        response = self.client.post("/api/login", json=[1])
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.get_json())

    def test_logout_clears_session(self):
        self.register()
        self.assertEqual(self.client.post("/api/logout").status_code, 204)
        self.assertEqual(self.client.get("/api/me").status_code, 401)

    # ---------- 页面与错误格式 ----------

    def test_pages_are_served(self):
        for path in ("/", "/login", "/register", "/fridge"):
            with self.subTest(path=path):
                # 页面响应里带文件句柄，用 with 保证用完后关闭
                with self.client.get(path) as response:
                    self.assertEqual(response.status_code, 200)
                    self.assertIn("text/html", response.content_type)
                    self.assertIn(b"<html", response.data)
                    self.assertIn(
                        "script-src 'self'", response.headers["Content-Security-Policy"]
                    )

    def test_api_errors_are_json(self):
        response = self.client.get("/api/no-such-endpoint")
        self.assertEqual(response.status_code, 404)
        self.assertIn("error", response.get_json())


if __name__ == "__main__":
    unittest.main()
