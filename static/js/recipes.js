// 菜谱推荐页：按冰箱里能用上的食材推荐能做的菜。未登录时跳到登录页，登录后会自动回到本页

// 跳到登录页，登录后会自动回到本页
function redirectToLogin() {
  location.href = `/login?next=${encodeURIComponent("/recipes")}`;
}

// 显示页面上方的错误提示
function showError(message) {
  const errorElement = document.getElementById("recipes-error");
  errorElement.textContent = message;
  errorElement.hidden = false;
}

// 一份菜谱卡片：绿色标签是能用上的食材，灰色标签是还缺的
function renderRecipe(recipe) {
  const item = createElement("li", "recipe");

  const head = createElement("div", "recipe__head");
  head.appendChild(createElement("h2", "recipe__name", recipe.name));
  const status = createElement("span", "recipe__status");
  if (recipe.matched.length === 0) {
    status.textContent = "食材都不齐";
    status.classList.add("recipe__status--none");
  } else if (recipe.missing.length === 0) {
    status.textContent = "马上能做";
    status.classList.add("recipe__status--ready");
  } else {
    status.textContent = `还缺 ${recipe.missing.length} 种`;
    status.classList.add("recipe__status--partial");
  }
  head.appendChild(status);

  const have = createElement("div", "recipe__line");
  if (recipe.matched.length) {
    have.appendChild(createElement("span", "recipe__line-label", "用上"));
    recipe.matched.forEach((name) => have.appendChild(createElement("span", "chip chip--have", name)));
  }

  const missing = createElement("div", "recipe__line");
  if (recipe.missing.length) {
    missing.appendChild(createElement("span", "recipe__line-label", "还缺"));
    recipe.missing.forEach((name) => missing.appendChild(createElement("span", "chip chip--missing", name)));
  }

  item.append(head, have, missing, createElement("p", "recipe__steps", recipe.steps));
  return item;
}

// 拉取推荐列表并渲染
async function loadRecipes() {
  try {
    const recipes = (await API.suggestedRecipes()).recipes;
    const list = document.getElementById("recipe-list");
    list.textContent = "";
    recipes.forEach((recipe) => list.appendChild(renderRecipe(recipe)));
    // 冰箱里没有能用的食材时，提示先去登记
    const emptyTip = document.getElementById("recipes-empty");
    emptyTip.hidden = !(recipes.length && recipes.every((recipe) => recipe.matched.length === 0));
  } catch (error) {
    if (error.status === 401) {
      redirectToLogin();
      return;
    }
    showError("菜谱加载失败，请刷新页面重试");
  }
}

document.addEventListener("DOMContentLoaded", async () => {
  let user;
  try {
    user = await API.me();
  } catch (error) {
    if (error.status === 401) {
      redirectToLogin();
    } else {
      showError("加载失败，请刷新页面重试");
    }
    return;
  }

  document.getElementById("recipes-content").hidden = false;
  await loadRecipes();
});
