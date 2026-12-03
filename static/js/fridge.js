// 我的冰箱页：登记食材、显示和管理食材列表（修改数量、编辑、删除），
// 页面顶部汇总展示到期提醒。未登录时跳到登录页，登录后会自动回到本页

// 当前食材列表数据和列表项的行内操作状态（同一时间只有一个项处于某个状态）：
// editingQuantityId 是「修改数量」的快速编辑，editingFoodId 是「编辑」整项，
// deletingId 是「删除」的二次确认
let currentFoods = [];
let editingQuantityId = null;
let editingFoodId = null;
let deletingId = null;

// 关闭所有行内操作状态并重绘列表
function closeItemEditors() {
  editingQuantityId = null;
  editingFoodId = null;
  deletingId = null;
  renderFoods(currentFoods);
}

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
  const days = daysUntilExpiry(expiresOn);
  const text = days < 0 ? `已过期 ${-days} 天` : days === 0 ? "今天到期" : `还剩 ${days} 天`;
  const className =
    days < 0 ? "food__status--expired" : days <= EXPIRING_SOON_DAYS ? "food__status--soon" : "food__status--fresh";
  return { text, className };
}

// 页面顶部的到期提醒横条：没有需要关注的食材时隐藏
function renderExpiryAlert(foods) {
  const element = document.getElementById("expiry-alert");
  const message = expiryReminderText(summarizeFoods(foods));
  if (!message) {
    element.hidden = true;
    return;
  }
  element.textContent = message;
  element.className = `alert ${expiryAlertClass(summarizeFoods(foods))}`;
  element.hidden = false;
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
    if (food.id === editingFoodId) {
      info.appendChild(foodEditor(food));
    } else if (food.id === deletingId) {
      info.appendChild(deleteConfirm(food));
    } else {
      info.append(name, foodMeta(food));
      if (food.notes) info.appendChild(createElement("div", "food__notes", `备注：${food.notes}`));
    }

    const status = expiryStatus(food.expires_on);
    const item = createElement("li", "food");
    item.append(info, createElement("span", `food__status ${status.className}`, status.text));
    list.appendChild(item);
  });

  emptyElement.hidden = foods.length > 0;
}

// 数量行：数量文本 + 「修改数量 / 编辑 / 删除」按钮
function foodMeta(food) {
  const meta = createElement("div", "food__meta", `${food.quantity} ${food.unit} · ${food.expires_on} 到期`);

  const editQuantityButton = createElement("button", "food__edit", "修改数量");
  editQuantityButton.type = "button";
  editQuantityButton.addEventListener("click", () => {
    editingFoodId = null;
    deletingId = null;
    editingQuantityId = food.id;
    renderFoods(currentFoods);
  });

  const editButton = createElement("button", "food__edit", "编辑");
  editButton.type = "button";
  editButton.addEventListener("click", () => {
    editingQuantityId = null;
    deletingId = null;
    editingFoodId = food.id;
    renderFoods(currentFoods);
  });

  const deleteButton = createElement("button", "food__edit food__edit--danger", "删除");
  deleteButton.type = "button";
  deleteButton.addEventListener("click", () => {
    editingQuantityId = null;
    editingFoodId = null;
    deletingId = food.id;
    renderFoods(currentFoods);
  });

  meta.append(editQuantityButton, editButton, deleteButton);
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
    closeItemEditors();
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
      closeItemEditors();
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

// 整项编辑表单：名称、数量、单位、分类、到期日期、备注，回车提交、Esc 取消。
// 编辑允许把到期日期留在过去（和登记的规则不同，见 Validators.foodExpiryDate）
function foodEditor(food) {
  const form = createElement("form", "food-editor");

  // 紧凑字段：label + 控件 + 错误提示，错误结构复用登记表单的 .field__error
  const makeField = (labelText, control) => {
    const label = createElement("label", null, labelText);
    label.htmlFor = control.id;
    const error = createElement("p", "field__error");
    error.id = `${control.id}-error`;
    control.setAttribute("aria-describedby", error.id);
    const field = createElement("div", "food-editor__field");
    field.append(label, control, error);
    return field;
  };

  const nameInput = createElement("input");
  nameInput.type = "text";
  nameInput.id = "edit-name";
  nameInput.maxLength = 50;
  nameInput.value = food.name;

  const quantityInput = createElement("input");
  quantityInput.type = "number";
  quantityInput.id = "edit-quantity";
  quantityInput.min = "0";
  quantityInput.max = "9999";
  quantityInput.step = "0.01";
  quantityInput.inputMode = "decimal";
  quantityInput.value = String(food.quantity);

  const unitSelect = createElement("select");
  unitSelect.id = "edit-unit";
  fillSelect(unitSelect, FOOD_UNITS, food.unit);

  const categorySelect = createElement("select");
  categorySelect.id = "edit-category";
  fillSelect(categorySelect, FOOD_CATEGORIES, food.category);

  const expiresInput = createElement("input");
  expiresInput.type = "date";
  expiresInput.id = "edit-expires_on";
  expiresInput.value = food.expires_on;

  const notesInput = createElement("input");
  notesInput.type = "text";
  notesInput.id = "edit-notes";
  notesInput.maxLength = 200;
  notesInput.value = food.notes;

  // 数量和单位并排占一行
  const quantityRow = createElement("div", "food-editor__row");
  quantityRow.append(makeField("数量", quantityInput), makeField("单位", unitSelect));

  const editorError = createElement("p", "food__error");
  editorError.hidden = true;

  const save = async () => {
    UI.clearErrors(form);
    editorError.hidden = true;

    // Validators 返回 true 表示通过，否则返回错误提示
    const fields = [
      [nameInput, Validators.foodName(nameInput.value.trim())],
      [categorySelect, Validators.foodCategory(categorySelect.value)],
      [quantityInput, Validators.foodQuantity(quantityInput.value)],
      [unitSelect, Validators.foodUnit(unitSelect.value)],
      [expiresInput, Validators.foodExpiryDate(expiresInput.value, { allowPast: true })],
      [notesInput, Validators.foodNotes(notesInput.value.trim())],
    ];
    let valid = true;
    for (const [input, result] of fields) {
      if (result !== true) {
        UI.fieldError(input, result);
        valid = false;
      }
    }
    if (!valid) return;

    const saveButton = form.querySelector('button[type="submit"]');
    UI.setLoading(saveButton, true);
    try {
      await API.updateFood(food.id, {
        name: nameInput.value.trim(),
        category: categorySelect.value,
        quantity: Number(quantityInput.value),
        unit: unitSelect.value,
        expires_on: expiresInput.value,
        notes: notesInput.value.trim(),
      });
      closeItemEditors();
      await loadFoods();
    } catch (error) {
      if (error.status === 401) {
        redirectToLogin();
        return;
      }
      UI.setLoading(saveButton, false);
      const fieldInput = error.field && form.querySelector(`#edit-${error.field}`);
      if (fieldInput) {
        UI.fieldError(fieldInput, error.message);
      } else {
        editorError.textContent = error.message;
        editorError.hidden = false;
      }
      // 404 说明列表已过期（食材已被删除），刷新列表后编辑器会随条目一起消失
      if (error.status === 404) await loadFoods();
    }
  };

  const cancel = () => closeItemEditors();

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    save();
  });
  form.addEventListener("keydown", (event) => {
    if (event.key === "Escape") cancel();
  });

  const actions = createElement("div", "food-editor__actions");
  const saveButton = createElement("button", "btn btn--primary btn--small", "保存");
  saveButton.type = "submit";
  const cancelButton = createElement("button", "btn btn--ghost btn--small", "取消");
  cancelButton.type = "button";
  cancelButton.addEventListener("click", cancel);
  actions.append(saveButton, cancelButton);

  form.append(
    makeField("食材名称", nameInput),
    quantityRow,
    makeField("分类", categorySelect),
    makeField("到期日期", expiresInput),
    makeField("备注", notesInput),
    actions,
    editorError,
  );

  // 渲染完成后把焦点放进名称输入框
  queueMicrotask(() => nameInput.focus());
  return form;
}

// 删除的行内二次确认：删除不可恢复，先确认一次再调接口
function deleteConfirm(food) {
  const confirmBox = createElement("div", "food__confirm");
  confirmBox.appendChild(
    createElement("span", "food__confirm-text", `吃掉或扔掉了？确定要删除「${food.name}」吗？删除后不能恢复。`),
  );

  const confirmButton = createElement("button", "btn btn--danger btn--small", "删除");
  confirmButton.type = "button";
  confirmButton.addEventListener("click", async () => {
    UI.setLoading(confirmButton, true);
    try {
      await API.deleteFood(food.id);
      closeItemEditors();
      await loadFoods();
    } catch (error) {
      if (error.status === 401) {
        redirectToLogin();
        return;
      }
      UI.setLoading(confirmButton, false);
      if (error.status === 404) {
        // 404 说明列表已过期（食材已被删除），刷新列表后确认条会随条目一起消失
        await loadFoods();
      } else {
        showError(error.message);
      }
    }
  });

  const cancelButton = createElement("button", "btn btn--ghost btn--small", "取消");
  cancelButton.type = "button";
  cancelButton.addEventListener("click", closeItemEditors);

  confirmBox.append(confirmButton, cancelButton);
  return confirmBox;
}

// 拉取食材列表并渲染
async function loadFoods() {
  try {
    currentFoods = (await API.listFoods()).foods;
    renderFoods(currentFoods);
    renderExpiryAlert(currentFoods);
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
