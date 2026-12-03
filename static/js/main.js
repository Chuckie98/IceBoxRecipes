// 全站通用脚本：接口请求封装、校验规则、表单工具、导航栏渲染。
// 每个页面最先加载本文件，其他页面脚本依赖这里的 API、Validators、UI。

const API = (() => {
  // 统一的请求封装：自动带 Cookie、序列化 JSON；非 2xx 时抛出带 status / field 的 Error
  async function request(path, { method = "GET", body } = {}) {
    const response = await fetch(path, {
      method,
      credentials: "same-origin",
      headers: body === undefined ? {} : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });

    let data = null;
    try {
      data = await response.json();
    } catch (error) {
      // 204 等没有响应体的情况，data 保持为 null
    }

    if (!response.ok) {
      const message = (data && data.error) || `请求失败（HTTP ${response.status}）`;
      const requestError = new Error(message);
      requestError.status = response.status;
      requestError.field = data && data.field;
      throw requestError;
    }
    return data;
  }

  return {
    request,
    // 获取当前登录用户；未登录时抛出 status 为 401 的 Error
    me: async () => (await request("/api/me")).user,
    register: (body) => request("/api/register", { method: "POST", body }),
    login: (body) => request("/api/login", { method: "POST", body }),
    logout: () => request("/api/logout", { method: "POST" }),
    // 食材：listFoods 返回 { foods: [...] }，createFood / updateFood 返回 { food: {...} }
    listFoods: () => request("/api/foods"),
    createFood: (body) => request("/api/foods", { method: "POST", body }),
    updateFood: (id, body) => request(`/api/foods/${id}`, { method: "PATCH", body }),
    // 删除成功返回 204，没有响应体
    deleteFood: (id) => request(`/api/foods/${id}`, { method: "DELETE" }),
    // 菜谱推荐：返回 { recipes: [...] }，按能用上的食材从多到少排列
    suggestedRecipes: () => request("/api/recipes"),
  };
})();

// 食材的可选分类和单位，与后端 foods.py 的 CATEGORIES、UNITS 保持一致
const FOOD_CATEGORIES = ["蔬菜", "水果", "肉禽", "水产", "蛋奶", "豆制品", "熟食", "主食", "调味料", "饮品", "其他"];
const FOOD_UNITS = ["个", "克", "公斤", "毫升", "升", "袋", "包", "盒", "瓶", "罐", "块", "把", "根", "片", "份"];

// 换行、制表符等控制字符，食材名称和备注里不允许出现
const CONTROL_CHARACTERS = /[\x00-\x1f\x7f]/;

// 解析 YYYY-MM-DD 格式的日期；不是真实日期时返回 null。
// 统一用 UTC 零点表示"日历上的某一天"，这样两个日期相减不受时区和夏令时影响
function parseDate(value) {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (!match) return null;
  const date = new Date(Date.UTC(match[1], match[2] - 1, match[3]));
  const isRealDate =
    date.getUTCFullYear() === Number(match[1]) &&
    date.getUTCMonth() === Number(match[2]) - 1 &&
    date.getUTCDate() === Number(match[3]);
  return isRealDate ? date : null;
}

// 用户所在时区的"今天"，同样换算成 UTC 零点，方便和 parseDate 的结果比较
function todayDate() {
  const now = new Date();
  return new Date(Date.UTC(now.getFullYear(), now.getMonth(), now.getDate()));
}

// 距离到期不超过这么多天的食材算「即将到期」，列表标记和到期提醒共用
const EXPIRING_SOON_DAYS = 3;

// 距离到期天数：0 表示今天到期，负数表示已过期 N 天
function daysUntilExpiry(expiresOn) {
  return Math.round((parseDate(expiresOn) - todayDate()) / 86400000);
}

// 把食材按到期情况分组，到期提醒的各个展示位置共用同一份结果：
// expired 已过期 / today 今天到期 / soon 即将到期（1 ~ EXPIRING_SOON_DAYS 天）
function summarizeFoods(foods) {
  const groups = { expired: [], today: [], soon: [] };
  foods.forEach((food) => {
    const days = daysUntilExpiry(food.expires_on);
    if (days < 0) groups.expired.push(food);
    else if (days === 0) groups.today.push(food);
    else if (days <= EXPIRING_SOON_DAYS) groups.soon.push(food);
  });
  return groups;
}

// 拼到期提醒文案；没有需要关注的食材时返回空字符串。
// 名称最多列 5 个，超出时显示「等 N 样」，避免文案过长
function expiryReminderText(groups) {
  const names = (list) =>
    list.slice(0, 5).map((food) => food.name).join("、") + (list.length > 5 ? ` 等 ${list.length} 样` : "");
  const parts = [];
  if (groups.expired.length) parts.push(`${names(groups.expired)} 已过期`);
  if (groups.today.length) parts.push(`${names(groups.today)} 今天到期`);
  if (groups.soon.length) parts.push(`${names(groups.soon)} ${EXPIRING_SOON_DAYS} 天内到期`);
  return parts.length ? `到期提醒：${parts.join("；")}，优先吃掉快过期的食材。` : "";
}

// 提醒横条的严重级别：有过期或今天到期的用红色，只有即将到期的用黄色
function expiryAlertClass(groups) {
  return groups.expired.length || groups.today.length ? "alert--danger" : "alert--warning";
}

// 校验规则，与后端 auth.py、foods.py 保持一致：通过返回 true，否则返回错误提示
const Validators = {
  username(value) {
    return /^[A-Za-z0-9_\u4e00-\u9fff]{2,20}$/.test(value)
      ? true
      : "用户名需为 2~20 个字符，只能包含字母、数字、下划线或中文";
  },
  email(value) {
    return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value) ? true : "请输入有效的邮箱地址";
  },
  password(value) {
    return /^(?=.*[A-Za-z])(?=.*\d)[\s\S]{8,64}$/.test(value)
      ? true
      : "密码需为 8~64 位，且同时包含字母和数字";
  },
  foodName(value) {
    if (!value) return "请输入食材名称";
    return value.length <= 50 && !CONTROL_CHARACTERS.test(value)
      ? true
      : "食材名称不能超过 50 个字符，且不能包含换行等控制字符";
  },
  foodCategory(value) {
    return FOOD_CATEGORIES.includes(value) ? true : "请选择食材分类";
  },
  // 数量按输入框里的原始文本校验：只接受普通写法的数字（最多两位小数）
  foodQuantity(value) {
    return /^\d*(?:\.\d{1,2})?$/.test(value) && Number(value) > 0 && Number(value) <= 9999
      ? true
      : "数量需为大于 0 且不超过 9999 的数字，最多两位小数";
  },
  foodUnit(value) {
    return FOOD_UNITS.includes(value) ? true : "请选择数量单位";
  },
  // allowPast=true 用于「我的冰箱」的编辑表单：列表里允许已过期的食材，
  // 编辑时不应被迫改日期；登记新食材（默认）不允许过去的日期
  foodExpiryDate(value, { allowPast = false } = {}) {
    const date = parseDate(value);
    if (!date) return "请输入有效的到期日期";
    return allowPast || date >= todayDate() ? true : "到期日期不能早于今天";
  },
  foodNotes(value) {
    return value.length <= 200 && !CONTROL_CHARACTERS.test(value)
      ? true
      : "备注不能超过 200 个字符，且不能包含换行等控制字符";
  },
};

const UI = {
  // 在输入框下方显示错误信息，并设置 aria 属性方便读屏软件
  fieldError(input, message) {
    const errorElement = document.getElementById(`${input.id}-error`);
    if (errorElement) errorElement.textContent = message;
    input.setAttribute("aria-invalid", "true");
  },

  // 清空表单内所有字段错误和顶部提示
  clearErrors(form) {
    form.querySelectorAll(".field__error").forEach((element) => {
      element.textContent = "";
    });
    form.querySelectorAll("[aria-invalid]").forEach((element) => {
      element.removeAttribute("aria-invalid");
    });
    UI.alert("");
  },

  // 表单顶部的整体提示，用于不归属某个字段的错误；传空字符串表示隐藏
  alert(message) {
    const element = document.getElementById("form-alert");
    if (!element) return;
    element.textContent = message;
    element.hidden = !message;
  },

  // 请求期间禁用按钮并把文字换成"请稍候"，结束后还原
  setLoading(button, loading) {
    button.disabled = loading;
    if (loading) {
      button.dataset.label = button.textContent;
      button.textContent = "请稍候…";
    } else if (button.dataset.label) {
      button.textContent = button.dataset.label;
      delete button.dataset.label;
    }
  },
};

// 创建元素的简写
function createElement(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

// 生成导航链接；page 是链接目标页的标识（对应 body 的 data-page），当前页时高亮
function navLink(href, text, page, className = "nav__link") {
  const link = createElement("a", className, text);
  link.href = href;
  if (page === document.body.dataset.page) {
    link.classList.add("nav__link--active");
    link.setAttribute("aria-current", "page");
  }
  return link;
}

// 根据登录状态渲染顶部导航栏
async function renderNav() {
  const nav = document.getElementById("site-nav");
  if (!nav) return;

  let user = null;
  try {
    user = await API.me();
  } catch (error) {
    // 401 表示未登录，属于正常情况；其他错误也先按未登录展示
  }

  const currentPage = document.body.dataset.page;
  nav.textContent = "";

  const brand = navLink("/", "IceBox 冰箱菜谱", null, "nav__brand");
  const links = createElement("div", "nav__links");
  links.appendChild(navLink("/", "首页", "index"));

  if (user) {
    const fridgeLink = navLink("/fridge", "我的冰箱", "fridge");
    links.appendChild(fridgeLink);
    links.appendChild(navLink("/recipes", "菜谱", "recipes"));
    // 登录时顺带拉一次食材，给「我的冰箱」加过期 / 今天到期的数量徽标。
    // 放在导航渲染之后异步进行，拉取失败就不显示徽标，不影响导航展示
    API.listFoods()
      .then((data) => {
        const groups = summarizeFoods(data.foods);
        const count = groups.expired.length + groups.today.length;
        if (count > 0) fridgeLink.appendChild(createElement("span", "nav__badge", String(count)));
      })
      .catch(() => {});
    links.appendChild(createElement("span", "nav__user", `你好，${user.username}`));
    const logoutButton = createElement("button", "btn btn--ghost btn--small", "退出");
    logoutButton.type = "button";
    // 无论退出接口是否成功都回到首页，由首页重新判断登录状态
    logoutButton.addEventListener("click", async () => {
      try {
        await API.logout();
      } finally {
        location.href = "/";
      }
    });
    links.appendChild(logoutButton);
  } else {
    links.appendChild(navLink("/login", "登录", "login"));
    links.appendChild(navLink("/register", "注册", "register", "btn btn--primary btn--small"));
  }

  nav.append(brand, links);
}

document.addEventListener("DOMContentLoaded", renderNav);
