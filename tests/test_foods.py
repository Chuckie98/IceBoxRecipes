"""食材接口的集成测试。

运行方式（项目根目录）：python -m unittest discover -s tests
"""

import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from app import create_app

PASSWORD = "Fridge1234"


def days_from_today(days):
    return str(date.today() + timedelta(days=days))


VALID = {
    "name": "西红柿",
    "category": "蔬菜",
    "quantity": 3,
    "unit": "个",
    "expires_on": days_from_today(7),
    "notes": "",
}


class FoodsTestCase(unittest.TestCase):
    def setUp(self):
        # 每个用例使用独立的临时数据目录
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.app = create_app(instance_dir=Path(self._tmp.name))
        self.client = self.app.test_client()

    def register(self, client, username):
        """注册并登录一个用户（注册接口会自动登录）"""
        response = client.post(
            "/api/register",
            json={"username": username, "email": f"{username}@example.com", "password": PASSWORD},
        )
        self.assertEqual(response.status_code, 201)

    def add_food(self, client=None, **overrides):
        return (client or self.client).post("/api/foods", json={**VALID, **overrides})

    # ---------- 登记食材 ----------

    def test_create_returns_food(self):
        self.register(self.client, "fridge_01")
        response = self.add_food()
        self.assertEqual(response.status_code, 201)
        food = response.get_json()["food"]
        self.assertEqual(food["name"], "西红柿")
        self.assertEqual(food["category"], "蔬菜")
        self.assertEqual(food["quantity"], 3)
        self.assertEqual(food["unit"], "个")
        self.assertEqual(food["expires_on"], days_from_today(7))
        # user_id 是内部字段，不下发
        self.assertNotIn("user_id", food)

    def test_create_accepts_fractional_quantity_and_today(self):
        self.register(self.client, "fridge_01")
        response = self.add_food(name="牛肉", category="肉禽", quantity=0.5, unit="公斤", expires_on=days_from_today(0))
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["food"]["quantity"], 0.5)

    def test_create_strips_surrounding_whitespace(self):
        self.register(self.client, "fridge_01")
        response = self.add_food(name="  西红柿 ", notes="  ")
        food = response.get_json()["food"]
        self.assertEqual(food["name"], "西红柿")
        self.assertEqual(food["notes"], "")

    def test_create_requires_login(self):
        response = self.add_food()
        self.assertEqual(response.status_code, 401)
        self.assertIn("error", response.get_json())

    def test_create_requires_json(self):
        self.register(self.client, "fridge_01")
        response = self.client.post(
            "/api/foods", data=VALID, content_type="application/x-www-form-urlencoded"
        )
        self.assertEqual(response.status_code, 400)

    def test_create_rejects_non_object_json_body(self):
        self.register(self.client, "fridge_01")
        for body in ([1], "文字", None):
            with self.subTest(body=body):
                response = self.client.post("/api/foods", json=body)
                self.assertEqual(response.status_code, 400)
                self.assertIn("error", response.get_json())

    def test_create_validation_errors(self):
        self.register(self.client, "fridge_01")
        cases = [
            ({"name": ""}, "name"),
            ({"name": "菜" * 51}, "name"),
            ({"name": "西红\n柿"}, "name"),
            ({"category": "家电"}, "category"),
            ({"quantity": 0}, "quantity"),
            ({"quantity": -1}, "quantity"),
            ({"quantity": 10000}, "quantity"),
            ({"quantity": 0.123}, "quantity"),
            ({"quantity": "3"}, "quantity"),
            ({"quantity": float("nan")}, "quantity"),
            ({"unit": "桶"}, "unit"),
            ({"expires_on": ""}, "expires_on"),
            ({"expires_on": "2026/12/10"}, "expires_on"),
            ({"expires_on": "2026-02-30"}, "expires_on"),
            ({"expires_on": days_from_today(-1)}, "expires_on"),
            ({"notes": "记" * 201}, "notes"),
        ]
        for overrides, field in cases:
            with self.subTest(overrides=overrides):
                response = self.add_food(**overrides)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.get_json()["field"], field)

    def test_invalid_food_is_not_saved(self):
        self.register(self.client, "fridge_01")
        self.add_food(quantity=0)
        self.assertEqual(self.client.get("/api/foods").get_json()["foods"], [])

    # ---------- 食材列表 ----------

    def test_list_requires_login(self):
        self.assertEqual(self.client.get("/api/foods").status_code, 401)

    def test_list_is_empty_before_adding(self):
        self.register(self.client, "fridge_01")
        self.assertEqual(self.client.get("/api/foods").get_json()["foods"], [])

    def test_list_returns_own_foods_soonest_expiry_first(self):
        self.register(self.client, "fridge_01")
        self.add_food(name="鸡蛋", expires_on=days_from_today(30))
        self.add_food(name="西红柿", expires_on=days_from_today(7))
        self.add_food(name="牛奶", expires_on=days_from_today(5))
        self.add_food(name="酸奶", expires_on=days_from_today(0))

        # 另一个用户的食材不应该出现在列表里
        other = self.app.test_client()
        self.register(other, "fridge_02")
        self.add_food(other, name="三文鱼")

        names = [food["name"] for food in self.client.get("/api/foods").get_json()["foods"]]
        self.assertEqual(names, ["酸奶", "牛奶", "西红柿", "鸡蛋"])
        other_names = [food["name"] for food in other.get("/api/foods").get_json()["foods"]]
        self.assertEqual(other_names, ["三文鱼"])

    # ---------- 修改数量 ----------

    def create_one(self, **overrides):
        """登记一条食材并返回它的 id"""
        response = self.add_food(**overrides)
        self.assertEqual(response.status_code, 201)
        return response.get_json()["food"]["id"]

    def update_quantity(self, food_id, client=None, quantity=5):
        return (client or self.client).patch(f"/api/foods/{food_id}", json={"quantity": quantity})

    def test_update_changes_quantity(self):
        self.register(self.client, "fridge_01")
        food_id = self.create_one()
        response = self.update_quantity(food_id, quantity=2.5)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["food"]["quantity"], 2.5)
        self.assertEqual(self.client.get("/api/foods").get_json()["foods"][0]["quantity"], 2.5)
        # 数值不变时也视为修改成功
        self.assertEqual(self.update_quantity(food_id, quantity=2.5).status_code, 200)

    def test_update_keeps_other_fields(self):
        self.register(self.client, "fridge_01")
        food_id = self.create_one(name="鸡蛋", quantity=6)
        self.update_quantity(food_id, quantity=3)
        food = self.client.get("/api/foods").get_json()["foods"][0]
        self.assertEqual(food["quantity"], 3)
        self.assertEqual(food["name"], "鸡蛋")
        self.assertEqual(food["unit"], "个")

    def test_update_requires_login(self):
        self.assertEqual(self.update_quantity(1).status_code, 401)

    def test_update_requires_json(self):
        self.register(self.client, "fridge_01")
        response = self.client.patch(
            f"/api/foods/{self.create_one()}", data="quantity=5", content_type="application/x-www-form-urlencoded"
        )
        self.assertEqual(response.status_code, 400)

    def test_update_rejects_non_object_json_body(self):
        self.register(self.client, "fridge_01")
        food_id = self.create_one()
        for body in ([1], "文字", None):
            with self.subTest(body=body):
                response = self.client.patch(f"/api/foods/{food_id}", json=body)
                self.assertEqual(response.status_code, 400)
                self.assertIn("error", response.get_json())

    def test_update_validation_errors(self):
        self.register(self.client, "fridge_01")
        food_id = self.create_one()
        for quantity in (0, -1, 10000, 0.123, "3", True, None):
            with self.subTest(quantity=quantity):
                response = self.update_quantity(food_id, quantity=quantity)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.get_json()["field"], "quantity")
        # 非法请求不能改动数据
        self.assertEqual(self.client.get("/api/foods").get_json()["foods"][0]["quantity"], 3)

    def test_update_missing_food_returns_404(self):
        self.register(self.client, "fridge_01")
        response = self.update_quantity(999)
        self.assertEqual(response.status_code, 404)
        self.assertIn("error", response.get_json())

    def test_update_only_own_food(self):
        self.register(self.client, "fridge_01")
        food_id = self.create_one(name="西红柿")
        other = self.app.test_client()
        self.register(other, "fridge_02")
        # 改别人的食材按 404 处理，数据保持不变
        response = self.update_quantity(food_id, client=other, quantity=99)
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.client.get("/api/foods").get_json()["foods"][0]["quantity"], 3)

    def test_update_invalid_id_returns_404(self):
        self.register(self.client, "fridge_01")
        for path in ("/api/foods/abc", "/api/foods/0", "/api/foods/-1"):
            with self.subTest(path=path):
                response = self.client.patch(path, json={"quantity": 1})
                self.assertEqual(response.status_code, 404)

    # ---------- 编辑其他字段 ----------

    def test_update_all_fields(self):
        self.register(self.client, "fridge_01")
        food_id = self.create_one()
        response = self.client.patch(
            f"/api/foods/{food_id}",
            json={
                "name": "鲜牛奶",
                "category": "饮品",
                "quantity": 2,
                "unit": "盒",
                "expires_on": days_from_today(10),
                "notes": "开封了",
            },
        )
        self.assertEqual(response.status_code, 200)
        food = response.get_json()["food"]
        self.assertEqual(
            [food["name"], food["category"], food["quantity"], food["unit"], food["expires_on"], food["notes"]],
            ["鲜牛奶", "饮品", 2, "盒", days_from_today(10), "开封了"],
        )

    def test_update_single_field_keeps_others(self):
        self.register(self.client, "fridge_01")
        food_id = self.create_one(name="鸡蛋", notes="放门上")
        response = self.client.patch(f"/api/foods/{food_id}", json={"name": "土鸡蛋"})
        self.assertEqual(response.status_code, 200)
        food = self.client.get("/api/foods").get_json()["foods"][0]
        self.assertEqual(food["name"], "土鸡蛋")
        self.assertEqual(food["notes"], "放门上")

    def test_update_allows_expired_date(self):
        # 列表里允许已过期的食材，编辑时不应被迫改日期（和登记的规则不同）
        self.register(self.client, "fridge_01")
        food_id = self.create_one()
        response = self.client.patch(f"/api/foods/{food_id}", json={"expires_on": days_from_today(-3)})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.client.get("/api/foods").get_json()["foods"][0]["expires_on"], days_from_today(-3)
        )

    def test_update_field_validation_errors(self):
        self.register(self.client, "fridge_01")
        food_id = self.create_one()
        cases = [
            ({"name": ""}, "name"),
            ({"name": "菜" * 51}, "name"),
            ({"category": "家电"}, "category"),
            ({"unit": "桶"}, "unit"),
            ({"expires_on": "2026/12/10"}, "expires_on"),
            ({"expires_on": "2026-02-30"}, "expires_on"),
            ({"notes": "记" * 201}, "notes"),
        ]
        for overrides, field in cases:
            with self.subTest(overrides=overrides):
                response = self.client.patch(f"/api/foods/{food_id}", json=overrides)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.get_json()["field"], field)

    def test_update_empty_or_unknown_fields_rejected(self):
        self.register(self.client, "fridge_01")
        food_id = self.create_one()
        # 空请求体和只带内部字段的请求体都不能更新数据
        for body in ({}, {"user_id": 2, "id": 99}):
            with self.subTest(body=body):
                response = self.client.patch(f"/api/foods/{food_id}", json=body)
                self.assertEqual(response.status_code, 400)
        food = self.client.get("/api/foods").get_json()["foods"][0]
        self.assertEqual(food["id"], food_id)
        self.assertNotIn("user_id", food)

    # ---------- 删除 ----------

    def test_delete_removes_food(self):
        self.register(self.client, "fridge_01")
        food_id = self.create_one()
        response = self.client.delete(f"/api/foods/{food_id}")
        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.client.get("/api/foods").get_json()["foods"], [])

    def test_delete_requires_login(self):
        self.assertEqual(self.client.delete("/api/foods/1").status_code, 401)

    def test_delete_missing_food_returns_404(self):
        self.register(self.client, "fridge_01")
        response = self.client.delete("/api/foods/999")
        self.assertEqual(response.status_code, 404)
        self.assertIn("error", response.get_json())

    def test_delete_only_own_food(self):
        self.register(self.client, "fridge_01")
        food_id = self.create_one(name="西红柿")
        other = self.app.test_client()
        self.register(other, "fridge_02")
        # 删别人的食材按 404 处理，数据保持不变
        self.assertEqual(other.delete(f"/api/foods/{food_id}").status_code, 404)
        self.assertEqual(len(self.client.get("/api/foods").get_json()["foods"]), 1)

    def test_delete_invalid_id_returns_404(self):
        self.register(self.client, "fridge_01")
        for path in ("/api/foods/abc", "/api/foods/0", "/api/foods/-1"):
            with self.subTest(path=path):
                self.assertEqual(self.client.delete(path).status_code, 404)


if __name__ == "__main__":
    unittest.main()
