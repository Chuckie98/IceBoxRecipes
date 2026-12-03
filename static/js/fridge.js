// 我的冰箱页：登记食材、显示和管理食材列表。未登录时跳到登录页，登录后会自动回到本页

// 距离到期不超过这么多天的食材，在列表里用醒目颜色标出
const EXPIRING_SOON_DAYS = 3;

// 当前食材列表数据和正在修改数量的食材 id，renderFoods 依据它们渲染
let currentFoods = [];
let editingQuantityId = null;

// 跳到登录页，登录后会自动回到本页
function redirectToLogin() {
  location.href = `/login?next=${encodeURIComponent("/fridge")}`;
}

// 显示页面上方的错误提示
function showError(message) {
  const errorElement = document.getElementById("fridge-error");
  errorElement.textContent = message;
  errorElement.hidden = false;
}

// 把固定选项填进下拉框，defaultOption 是默认选中的那一项
function fillSelect(select, options, defaultOption) {
  options.forEach((option) => {
    select.add(new Option(option, option, option === defaultOption, option === defaultOption));
  });
}

// 根据到期日期算出状态文字和对应的样式类
function expiryStatus(expiresOn) {
  // 相差的天数：0 表示今天到期，负数表示已经过期
  const days = Math.round((parseDate(expiresOn) - todayDate()) / 86400000);
  const text = days < 0 ? `已过期 ${-days} 天` : days === 0 ? "今天到期" : `还剩 ${days} 天`;
  const className =
    days < 0 ? "food__status--expired" : days <= EXPIRING_SOON_DAYS ? "food__status--soon" : "food__status--fresh";
  return { text, className };
}

// 渲染食材列表；接口返回的顺序就是展示顺序（按到期日期从早到晚）
function renderFoods(foods) {
  const list = document.getElementById("food-list");
  const emptyElement = document.getElementById("food-list-empty");
  list.textContent = "";

  foods.forEach((food) => {
    const name = createElement("div", "food__name", food.name);
    name.appendChild(createElement("span", "tag", food.category));

    const info = createElement("div", "food__info");
    info.append(name, food.id === editingQuantityId ? quantityEditor(food) : foodMeta(food));
    if (food.notes) info.appendChild(createElement("div", "food__notes", `备注：${food.notes}`));

    const status = expiryStatus(food.expires_on);
    const item = createElement("li", "food");
    item.append(info, createElement("span", `food__status ${status.className}`, status.text));
    list.appendChild(item);
  });

  emptyElement.hidden = foods.length > 0;
}

// 数量行：数量文本 + 「修改数量」按钮
function foodMeta(food) {
  const meta = createElement("div", "food__meta", `${food.quantity} ${food.unit} · ${food.expires_on} 到期`);
  const editButton = createElement("button", "food__edit", "修改数量");
  editButton.type = "button";
  editButton.addEventListener("click", () => {
    editingQuantityId = food.id;
    renderFoods(currentFoods);
  });
  meta.appendChild(editButton);
  return meta;
}

// 数量编辑器：输入框 + 单位 + 保存 / 取消，回车保存、Esc 取消
function quantityEditor(food) {
  const editor = createElement("div", "food__qty-editor");

  const input = createElement("input");
  input.type = "number";
  input.min = "0";
  input.max = "9999";
  input.step = "0.01";
  input.inputMode = "decimal";
  input.value = String(food.quantity);
  input.setAttribute("aria-label", `${food.name}的新数量`);

  const errorElement = createElement("p", "food__error");
  errorElement.hidden = true;

  const showEditorError = (message) => {
    errorElement.textContent = message;
    errorElement.hidden = false;
    input.setAttribute("aria-invalid", "true");
  };

  const cancel = () => {
    editingQuantityId = null;
    renderFoods(currentFoods);
  };

  const save = async () => {
    const quantity = input.value.trim();
    const check = Validators.foodQuantity(quantity);
    if (check !== true) {
      showEditorError(check);
      return;
    }

    UI.setLoading(saveButton, true);
    try {
      await API.updateFood(food.id, { quantity: Number(quantity) });
      editingQuantityId = null;
      await loadFoods();
    } catch (error) {
      if (error.status === 401) {
        redirectToLogin();
        return;
      }
      UI.setLoading(saveButton, false);
      showEditorError(error.message);
      // 404 说明列表已过期（食材已被删除），刷新列表后编辑器会随条目一起消失
      if (error.status === 404) await loadFoods();
    }
  };

  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
      save();
    } else if (event.key === "Escape") {
      cancel();
    }
  });

  const saveButton = createElement("button", "btn btn--primary btn--small", "保存");
  saveButton.type = "button";
  saveButton.addEventListener("click", save);

  const cancelButton = createElement("button", "btn btn--ghost btn--small", "取消");
  cancelButton.type = "button";
  cancelButton.addEventListener("click", cancel);

  editor.append(input, createElement("span", "food__qty-unit", food.unit), saveButton, cancelButton, errorElement);

  // 渲染完成后把焦点放进输入框并全选，方便直接输入新数量
  queueMicrotask(() => {
    input.focus();
    input.select();
  });
  return editor;
}

// 拉取食材列表并渲染
async function loadFoods() {
  try {
    currentFoods = (await API.listFoods()).foods;
    renderFoods(currentFoods);
  } catch (error) {
    if (error.status === 401) {
      redirectToLogin();
      return;
    }
    showError("食材列表加载失败，请刷新页面重试");
  }
}

// 初始化登记表单：校验、提交，成功后清空表单并刷新列表
function initFoodForm() {
  const form = document.getElementById("food-form");
  const nameInput = document.getElementById("name");
  const quantityInput = document.getElementById("quantity");
  const unitSelect = document.getElementById("unit");
  const categorySelect = document.getElementById("category");
  const expiresInput = document.getElementById("expires_on");
  const notesInput = document.getElementById("notes");
  const submitButton = form.querySelector('button[type="submit"]');
  const successElement = document.getElementById("form-success");

  fillSelect(unitSelect, FOOD_UNITS, "个");
  fillSelect(categorySelect, FOOD_CATEGORIES, "其他");

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    UI.clearErrors(form);
    successElement.hidden = true;

    const food = {
      name: nameInput.value.trim(),
      category: categorySelect.value,
      quantity: Number(quantityInput.value),
      unit: unitSelect.value,
      expires_on: expiresInput.value,
      notes: notesInput.value.trim(),
    };

    // Validators 返回 true 表示通过，否则返回错误提示
    const fields = [
      [nameInput, Validators.foodName(food.name)],
      [categorySelect, Validators.foodCategory(food.category)],
      [quantityInput, Validators.foodQuantity(quantityInput.value)],
      [unitSelect, Validators.foodUnit(food.unit)],
      [expiresInput, Validators.foodExpiryDate(food.expires_on)],
      [notesInput, Validators.foodNotes(food.notes)],
    ];
    let valid = true;
    for (const [input, result] of fields) {
      if (result !== true) {
        UI.fieldError(input, result);
        valid = false;
      }
    }
    if (!valid) return;

    UI.setLoading(submitButton, true);
    try {
      await API.createFood(food);
    } catch (error) {
      const fieldInput = error.field && document.getElementById(error.field);
      if (fieldInput) {
        UI.fieldError(fieldInput, error.message);
      } else {
        UI.alert(error.message);
      }
      return;
    } finally {
      UI.setLoading(submitButton, false);
    }

    // reset 会把各个输入框恢复成默认值（单位：个，分类：其他）
    form.reset();
    successElement.textContent = `已把「${food.name}」放进冰箱`;
    successElement.hidden = false;
    nameInput.focus();
    await loadFoods();
  });
}

document.addEventListener("DOMContentLoaded", async () => {
  // 表单一直在页面里（只是登录确认前隐藏着），提交处理器必须在脚本执行时就挂上：
  // 如果等 API.me() 完成后再挂，这段空窗里提交表单会触发浏览器原生 GET 提交，
  // 页面跳转、填的内容全部丢失
  initFoodForm();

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

  document.getElementById("fridge-username").textContent = user.username;
  document.getElementById("fridge-content").hidden = false;
  await loadFoods();
});
