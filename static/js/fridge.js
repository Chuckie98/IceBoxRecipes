// 我的冰箱页：需要登录。未登录时跳到登录页，登录后会自动回到本页
document.addEventListener("DOMContentLoaded", async () => {
  let user;
  try {
    user = await API.me();
  } catch (error) {
    const errorElement = document.getElementById("fridge-error");
    if (error.status === 401) {
      location.href = `/login?next=${encodeURIComponent("/fridge")}`;
    } else if (errorElement) {
      errorElement.textContent = "加载失败，请刷新页面重试";
      errorElement.hidden = false;
    }
    return;
  }

  const nameElement = document.getElementById("fridge-username");
  if (nameElement) nameElement.textContent = user.username;
});
