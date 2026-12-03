# IceBoxRecipes

This project aims to provide users with reminders about the expiration dates of food in their refrigerators, as well as information on leftover food.

IceBox 冰箱菜谱：记录冰箱里食材的保质期并在临期前提醒，同时根据剩余食材推荐菜谱。

## 功能

- [x] 用户注册、登录、退出
- [x] 食材登记（登记进冰箱的食材，按到期日期排列显示）
- [x] 修改食材数量
- [x] 编辑食材信息（名称、分类、数量、单位、到期日期、备注）
- [x] 删除食材（吃掉或扔掉后从冰箱移除）
- [x] 到期提醒（冰箱页和首页的汇总提示、导航栏数量徽标）
- [x] 剩余食材菜谱（内置示例菜谱，按冰箱里能用上的食材推荐，已过期的食材不参与匹配）
- [ ] 接入真实菜谱数据源

## 本地运行

环境要求：Python 3.9 及以上（开发时使用 3.14.6，其他版本未验证）。

```bash
# 1. 创建虚拟环境并安装依赖
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt

# 2. 启动开发服务器
.venv/Scripts/python run.py
```

打开 http://127.0.0.1:5000 即可访问。（PowerShell 下把路径写成 `.venv\Scripts\python`。）

## 运行测试

```bash
.venv/Scripts/python -m unittest discover -s tests
```
