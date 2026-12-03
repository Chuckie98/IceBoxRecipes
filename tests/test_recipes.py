"""菜谱推荐接口的集成测试。

运行方式（项目根目录）：python -m unittest discover -s tests
"""

import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from app import create_app
from recipes import RECIPES

PASSWORD = "{{SECRET_q7hsb2mv}}"


def days_from_today(days):
    return str(date.today() + timedelta(days=days))


class RecipesTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.app = create_app(instance_dir=Path(self._tmp.name))
        self.client = self.app.test_client()

    def register(self, client, username):
        response = client.post(
            "/api/register",
            json={"username": username, "email": f"{username}@example.com", "password": PASSWORD},
        )
        self.assertEqual(response.status_code, 201)

    def add_food(self, client=None, **overrides):
        food = {"name": "西红柿", "category": "蔬菜", "quantity": 1, "unit": "个", "expires_on": days_from_today(7)}
        food.update(overrides)
        return (client or self.client).post("/api/foods", json=food)

    def suggestions(self, client=None):
        response = (client or self.client).get("/api/recipes")
        self.assertEqual(response.status_code, 200)
        return response.get_json()["recipes"]

    # ---------- 基础 ----------

    def test_requires_login(self):
        self.assertEqual(self.client.get("/api/recipes").status_code, 401)

    def test_returns_all_recipes_with_expected_shape(self):
        self.register(self.client, "cook_01")
        recipes = self.suggestions()
        self.assertEqual(len(recipes), len(RECIPES))
        for recipe in recipes:
            self.assertEqual(set(recipe), {"name", "steps", "matched", "missing"})

    def test_no_food_means_no_match(self):
        self.register(self.client, "cook_01")
        by_name = {recipe["name"]: recipe for recipe in self.suggestions()}
        for recipe in RECIPES:
            got = by_name[recipe["name"]]
            self.assertEqual(got["matched"], [])
            self.assertEqual(got["missing"], recipe["ingredients"])

    # ---------- 匹配与排序 ----------

    def test_full_match_ranks_first(self):
        self.register(self.client, "cook_01")
        self.add_food(name="西红柿")
        self.add_food(name="鸡蛋", category="蛋奶")
        self.add_food(name="葱")
        self.add_food(name="米饭", category="主食")
        recipes = self.suggestions()
        # 西红柿炒鸡蛋和蛋炒饭都全匹配（matched 3、missing 0），按菜谱定义顺序稳定排序
        self.assertEqual(recipes[0]["name"], "西红柿炒鸡蛋")
        self.assertEqual(recipes[0]["matched"], ["西红柿", "鸡蛋", "葱"])
        self.assertEqual(recipes[0]["missing"], [])
        self.assertEqual(recipes[1]["name"], "蛋炒饭")
        # 之后的菜最多匹配到 1 种，排在后面
        self.assertGreaterEqual(len(recipes[0]["matched"]), len(recipes[2]["matched"]))

    def test_partial_match_lists_missing(self):
        self.register(self.client, "cook_01")
        self.add_food(name="西红柿")
        recipe = next(r for r in self.suggestions() if r["name"] == "西红柿炒鸡蛋")
        self.assertEqual(recipe["matched"], ["西红柿"])
        self.assertEqual(recipe["missing"], ["鸡蛋", "葱"])

    def test_ranked_by_matched_count(self):
        self.register(self.client, "cook_01")
        # 醋溜土豆丝能全匹配（3 种），西红柿炒鸡蛋只能匹配 1 种
        self.add_food(name="土豆")
        self.add_food(name="青椒")
        self.add_food(name="蒜")
        self.add_food(name="西红柿")
        recipes = self.suggestions()
        self.assertEqual(recipes[0]["name"], "醋溜土豆丝")
        tomato = next(r for r in recipes if r["name"] == "西红柿炒鸡蛋")
        self.assertEqual(tomato["matched"], ["西红柿"])
        self.assertLess(recipes.index(recipes[0]), recipes.index(tomato))

    def test_ranked_by_missing_count_when_matched_ties(self):
        self.register(self.client, "cook_01")
        # 只登记鸡蛋：韭菜炒蛋和西红柿炒鸡蛋都匹配 1 种，缺得少的排前面
        self.add_food(name="鸡蛋", category="蛋奶")
        recipes = self.suggestions()
        leek_index = next(i for i, r in enumerate(recipes) if r["name"] == "韭菜炒蛋")
        tomato_index = next(i for i, r in enumerate(recipes) if r["name"] == "西红柿炒鸡蛋")
        self.assertEqual(recipes[leek_index]["missing"], ["韭菜"])
        self.assertEqual(recipes[tomato_index]["missing"], ["西红柿", "葱"])
        self.assertLess(leek_index, tomato_index)

    def test_expired_food_does_not_match(self):
        self.register(self.client, "cook_01")
        # 今天到期还能用；改成昨天以后就算过期，不再参与匹配
        self.add_food(name="西红柿", expires_on=days_from_today(0))
        before = next(r for r in self.suggestions() if r["name"] == "西红柿炒鸡蛋")
        self.assertEqual(before["matched"], ["西红柿"])
        self.client.patch(
            f"/api/foods/{self.client.get('/api/foods').get_json()['foods'][0]['id']}",
            json={"expires_on": days_from_today(-1)},
        )
        after = next(r for r in self.suggestions() if r["name"] == "西红柿炒鸡蛋")
        self.assertEqual(after["matched"], [])
        self.assertIn("西红柿", after["missing"])

    def test_only_matches_own_foods(self):
        self.register(self.client, "cook_01")
        self.add_food(name="西红柿")
        other = self.app.test_client()
        self.register(other, "cook_02")
        recipe = next(r for r in self.suggestions(other) if r["name"] == "西红柿炒鸡蛋")
        self.assertEqual(recipe["matched"], [])
        self.assertIn("西红柿", recipe["missing"])


if __name__ == "__main__":
    unittest.main()
