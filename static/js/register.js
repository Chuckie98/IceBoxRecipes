// 注册页：校验表单、调用注册接口，成功后跳转到 next 指定的页面（默认首页）
document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("register-form");
  if (!form) return;

  const usernameInput = document.getElementById("username");
  const emailInput = document.getElementById("email");
  const passwordInput = document.getElementById("password");
  const confirmInput = document.getElementById("confirm-password");
  const submitButton = form.querySelector('button[type="submit"]');

  // 只允许站内相对路径，防止注册后被跳转到外部网站
  function nextUrl() {
    const next = new URLSearchParams(location.search).get("next");
    return next && next.startsWith("/") && !next.startsWith("//") ? next : "/";
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    UI.clearErrors(form);

    const username = usernameInput.value.trim();
    const email = emailInput.value.trim();
    const password = passwordInput.value;
    const confirmPassword = confirmInput.value;
    let valid = true;

    // Validators 返回 true 表示通过，否则返回错误提示
    const check = (input, result) => {
      if (result !== true) {
        UI.fieldError(input, result);
        valid = false;
      }
    };

    check(usernameInput, Validators.username(username));
    check(emailInput, Validators.email(email));
    const passwordResult = Validators.password(password);
    check(passwordInput, passwordResult);
    // 密码本身不合法时不再提示"两次不一致"，避免干扰
    if (passwordResult === true && confirmPassword !== password) {
      UI.fieldError(confirmInput, "两次输入的密码不一致");
      valid = false;
    }
    if (!valid) return;

    UI.setLoading(submitButton, true);
    try {
      await API.register({ username, email, password });
      location.href = nextUrl();
    } catch (error) {
      const fieldInput = error.field && document.getElementById(error.field);
      if (fieldInput) {
        UI.fieldError(fieldInput, error.message);
      } else {
        UI.alert(error.message);
      }
    } finally {
      UI.setLoading(submitButton, false);
    }
  });
});
