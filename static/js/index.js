// 首页：根据登录状态显示不同的操作按钮
document.addEventListener("DOMContentLoaded", async () => {
  const actions = document.getElementById("hero-actions");
  if (!actions) return;

  let user = null;
  try {
    user = await API.me();
  } catch (error) {
    // 未登录时展示注册 / 登录按钮
  }

  actions.textContent = "";
  if (user) {
    const welcome = createElement("span", "hero__welcome", `${user.username}，欢迎回来！`);
    const fridgeLink = createElement("a", "btn btn--primary", "进入我的冰箱");
    fridgeLink.href = "/fridge";
    actions.append(welcome, fridgeLink);

    // 登录后顺带检查到期情况，有过期 / 即将到期的食材就在首屏提醒。
    // 拉取失败就不提醒，不影响首页正常展示
    const reminder = document.getElementById("hero-reminder");
    try {
      const groups = summarizeFoods((await API.listFoods()).foods);
      const message = expiryReminderText(groups);
      if (message) {
        reminder.textContent = message;
        reminder.classList.add(expiryAlertClass(groups));
        reminder.hidden = false;
      }
    } catch (error) {}
  } else {
    const registerLink = createElement("a", "btn btn--primary", "免费注册");
    registerLink.href = "/register";
    const loginLink = createElement("a", "btn btn--secondary", "登录");
    loginLink.href = "/login";
    actions.append(registerLink, loginLink);
  }
});
