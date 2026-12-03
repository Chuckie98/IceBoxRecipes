"""菜谱推荐接口：按冰箱里的食材推荐能做的菜。

菜谱目前是内置的示例数据（家常菜），之后可以换成真实数据源。
按主要食材匹配，默认油盐酱醋等基础调料家里都有，不参与匹配。
"""

from datetime import date

from flask import Blueprint

from auth import current_user
from db import get_db

bp = Blueprint("recipes", __name__, url_prefix="/api")

# 内置示例菜谱：ingredients 只写主要食材，名称要和用户登记的食材名一致才能匹配上
RECIPES = [
    {
        "name": "西红柿炒鸡蛋",
        "ingredients": ["西红柿", "鸡蛋", "葱"],
        "steps": "鸡蛋打散炒至凝固盛出；西红柿下锅炒出汁，倒回鸡蛋，加盐和少许糖翻炒均匀。",
    },
    {
        "name": "蛋炒饭",
        "ingredients": ["米饭", "鸡蛋", "葱"],
        "steps": "鸡蛋炒散盛出；米饭下锅炒热炒散，倒回鸡蛋，加盐和葱花炒匀。",
    },
    {
        "name": "青椒肉丝",
        "ingredients": ["青椒", "猪肉", "蒜"],
        "steps": "猪肉切丝用酱油和淀粉抓匀，先滑炒变色盛出；蒜爆香，下青椒丝炒断生，倒回肉丝加盐炒匀。",
    },
    {
        "name": "醋溜土豆丝",
        "ingredients": ["土豆", "青椒", "蒜"],
        "steps": "土豆切丝泡水去淀粉；蒜爆香，下土豆丝大火翻炒，加醋和盐，起锅前放青椒丝。",
    },
    {
        "name": "可乐鸡翅",
        "ingredients": ["鸡翅", "可乐", "姜"],
        "steps": "鸡翅煎至两面金黄，倒可乐没过鸡翅，加姜片和酱油，大火收汁。",
    },
    {
        "name": "番茄炖牛腩",
        "ingredients": ["西红柿", "牛肉", "洋葱"],
        "steps": "牛肉切块焯水；炒香洋葱和西红柿，下牛肉加水炖一个半小时，加盐调味。",
    },
    {
        "name": "清蒸鱼",
        "ingredients": ["鱼", "葱", "姜"],
        "steps": "鱼身铺姜片，水开后大火蒸 8 分钟；倒掉汤汁，铺葱丝，淋热油和酱油。",
    },
    {
        "name": "凉拌黄瓜",
        "ingredients": ["黄瓜", "蒜", "香油"],
        "steps": "黄瓜拍碎切段，加蒜末、盐、醋和香油拌匀，冷藏 10 分钟更爽口。",
    },
    {
        "name": "手撕包菜",
        "ingredients": ["包菜", "蒜", "干辣椒"],
        "steps": "包菜撕成大片；蒜和干辣椒爆香，下包菜大火翻炒，加醋和盐炒匀。",
    },
    {
        "name": "韭菜炒蛋",
        "ingredients": ["韭菜", "鸡蛋"],
        "steps": "鸡蛋炒散盛出；韭菜下锅炒至变软，倒回鸡蛋加盐炒匀。",
    },
    {
        "name": "红烧排骨",
        "ingredients": ["排骨", "姜", "葱"],
        "steps": "排骨焯水；炒糖色后下排骨翻炒上色，加葱姜和酱油，加水没过，小火炖 40 分钟收汁。",
    },
    {
        "name": "白灼虾",
        "ingredients": ["虾", "葱", "姜"],
        "steps": "水中放葱段姜片烧开，下虾煮 2~3 分钟捞出；蘸酱油姜蒜末吃。",
    },
    {
        "name": "紫菜蛋花汤",
        "ingredients": ["紫菜", "鸡蛋", "香油"],
        "steps": "水烧开放紫菜，淋入蛋液搅出蛋花，加盐和香油，撒葱花出锅。",
    },
    {
        "name": "冬瓜汤",
        "ingredients": ["冬瓜", "葱"],
        "steps": "冬瓜去皮切片，水烧开后煮至透明，加盐和香油，撒葱花。",
    },
    {
        "name": "香蕉牛奶",
        "ingredients": ["香蕉", "牛奶"],
        "steps": "香蕉切段和牛奶一起打成奶昔，冷藏后更好喝。",
    },
    {
        "name": "蒜蓉青菜",
        "ingredients": ["青菜", "蒜"],
        "steps": "蒜切末爆香，下青菜大火翻炒至变软，加盐炒匀出锅。",
    },
]


@bp.get("/recipes")
def suggested_recipes():
    user = current_user()
    if user is None:
        return {"error": "未登录"}, 401

    # 已过期的食材不能吃了，不参与匹配；今天到期（expires_on >= 今天）的还能用
    today = date.today().isoformat()
    rows = get_db().execute(
        "SELECT DISTINCT name FROM foods WHERE user_id = ? AND expires_on >= ?",
        (user["id"], today),
    ).fetchall()
    available = {row["name"] for row in rows}

    suggestions = []
    for recipe in RECIPES:
        matched = [name for name in recipe["ingredients"] if name in available]
        missing = [name for name in recipe["ingredients"] if name not in available]
        suggestions.append(
            {
                "name": recipe["name"],
                "steps": recipe["steps"],
                "matched": matched,
                "missing": missing,
            }
        )

    # 能用上的食材多的排前面；一样多时，缺得少的排前面
    suggestions.sort(key=lambda item: (-len(item["matched"]), len(item["missing"])))
    return {"recipes": suggestions}
