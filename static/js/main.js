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
  };
})();

// 校验规则，与后端 auth.py 保持一致：通过返回 true，否则返回错误提示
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
    links.appendChild(navLink("/fridge", "我的冰箱", "fridge"));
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
