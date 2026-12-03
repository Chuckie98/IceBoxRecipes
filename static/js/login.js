// 登录页：校验表单、调用登录接口，成功后跳转到 next 指定的页面（默认首页）
document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("login-form");
  if (!form) return;

  const accountInput = document.getElementById("account");
  const passwordInput = document.getElementById("password");
  const submitButton = form.querySelector('button[type="submit"]');

  // 只允许站内相对路径，防止登录后被跳转到外部网站
  function nextUrl() {
    const next = new URLSearchParams(location.search).get("next");
    return next && next.startsWith("/") && !next.startsWith("//") ? next : "/";
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    UI.clearErrors(form);

    const account = accountInput.value.trim();
    const password = passwordInput.value;
    let valid = true;
    if (!account) {
      UI.fieldError(accountInput, "请输入用户名或邮箱");
      valid = false;
    }
    if (!password) {
      UI.fieldError(passwordInput, "请输入密码");
      valid = false;
    }
    if (!valid) return;

    UI.setLoading(submitButton, true);
    try {
      await API.login({ account, password });
      location.href = nextUrl();
    } catch (error) {
      if (error.field) {
        UI.fieldError(document.getElementById(error.field), error.message);
      } else {
        UI.alert(error.message);
      }
    } finally {
      UI.setLoading(submitButton, false);
    }
  });
});
