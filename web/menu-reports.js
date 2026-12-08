(() => {
  const section = document.getElementById("reports-section");
  if (!section) return;
  let restaurantId = null;
  let version = 0;
  let data = null;
  let formOpen = false;
  let notice = null;
  let preset = null;

  const el = (tag, text, className) => {
    const node = document.createElement(tag);
    if (text != null) node.textContent = text;
    if (className) node.className = className;
    return node;
  };
  const baht = (value) => (value == null ? "no price" : `฿${value}`);

  async function request(path, payload) {
    const response = await fetch(path, payload === undefined ? { cache: "no-store" } : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
    });
    let body = {};
    try { body = await response.json(); } catch (error) {}
    if (!response.ok) {
      const failure = new Error(body.error || "Something went wrong. Please try again.");
      failure.status = response.status;
      throw failure;
    }
    return body;
  }

  async function load() {
    const current = ++version;
    formOpen = false;
    notice = null;
    if (!restaurantId) { section.hidden = true; return; }
    if (!section.hidden) section.replaceChildren(el("h3", "Menu updates"), el("p", "Loading…", "report-empty"));
    try {
      const body = await request(`/api/reports?restaurant_id=${encodeURIComponent(restaurantId)}`);
      if (current === version) render(body);
    } catch (error) {
      if (current !== version) return;
      // Guests never see menu reports.
      if (error.status === 401) { section.hidden = true; return; }
      section.hidden = false;
      section.replaceChildren(el("h3", "Menu updates"), el("p", error.message, "report-error"));
    }
  }

  async function send(path, payload) {
    try {
      const body = await request(path, { restaurant_id: restaurantId, ...payload });
      if (body.result && body.result.state === "applied") formOpen = false;
      notice = body.result ? { text: body.result.message, ok: true } : null;
      render(body);
      return true;
    } catch (failure) {
      if (failure.status === 401) { load(); return false; }
      notice = { text: failure.message, ok: false };
      render(data);
      return false;
    }
  }

  function describe(report) {
    const what = el("div", null, "report-what");
    if (report.kind === "price_change") {
      what.append(el("span", report.old_price == null ? "Add price" : "Price change", "report-tag"),
        el("strong", report.variant ? `${report.dish} (${report.variant})` : report.dish),
        el("span", `${baht(report.old_price)} → ${baht(report.new_price)}`, "report-price"));
    } else {
      what.append(el("span", "New dish", "report-tag new"),
        el("strong", report.variant ? `${report.dish} (${report.variant})` : report.dish),
        el("span", `${report.cuisine} · ${report.category} · ${baht(report.new_price)}`, "report-price"));
    }
    return what;
  }

  function pendingList() {
    const list = el("div", null, "report-list");
    if (!data.reports.length) {
      list.append(el("p", "No changes are waiting for confirmation.", "report-empty"));
      return list;
    }
    data.reports.forEach((report) => {
      const item = el("article", null, "report");
      const progress = el("div", null, "report-progress");
      const bar = el("span", null, "bar");
      const fill = el("span");
      fill.style.width = `${Math.min(100, (report.confirmations / data.needed) * 100)}%`;
      bar.append(fill);
      progress.append(bar, el("span", `${report.confirmations} of ${data.needed} confirmed`));
      const actions = el("div", null, "report-actions");
      if (report.confirmed_by_me) {
        actions.append(el("span", "✓ You confirmed", "report-done"));
        const undo = el("button", "Take back", "link-button");
        undo.type = "button";
        undo.addEventListener("click", async () => {
          undo.disabled = true;
          if (!(await send("/api/reports/withdraw", { report_id: report.id }))) undo.disabled = false;
        });
        actions.append(undo);
      } else if (data.can_vote) {
        const confirm = el("button", "Confirm", "primary");
        confirm.type = "button";
        confirm.title = "I also saw this change at the restaurant";
        confirm.addEventListener("click", async () => {
          confirm.disabled = true;
          if (!(await send("/api/reports/confirm", { report_id: report.id }))) confirm.disabled = false;
        });
        actions.append(confirm);
      }
      item.append(describe(report), progress, actions);
      list.append(item);
    });
    return list;
  }

  function field(labelText, control) {
    const label = el("label", null, "report-field");
    label.append(el("span", labelText), control);
    return label;
  }

  function select(options, placeholder) {
    const box = el("select");
    const first = el("option", placeholder);
    first.value = "";
    box.append(first);
    options.forEach((option) => {
      const node = el("option", option.label);
      node.value = option.value;
      box.append(node);
    });
    return box;
  }

  function priceInput() {
    const input = el("input");
    input.type = "number"; input.min = "1"; input.max = "100000"; input.step = "1";
    input.inputMode = "numeric"; input.placeholder = "e.g. 60";
    return input;
  }

  function form() {
    const box = el("form", null, "report-form");
    box.noValidate = true;
    const kinds = el("div", null, "report-kinds");
    kinds.setAttribute("role", "radiogroup");
    kinds.setAttribute("aria-label", "What changed?");
    let kind = data.menu.length ? "price_change" : "new_dish";
    const start = preset;
    preset = null;
    const priceFields = el("div", null, "report-fields");
    const dishFields = el("div", null, "report-fields");

    const dishSelect = select(data.menu.map((item) => ({
      value: item.id,
      label: `${item.variant ? `${item.name} (${item.variant})` : item.name} — ${baht(item.price_thb)}`,
    })), "Choose a dish");
    const newPrice = priceInput();
    priceFields.append(field("Dish", dishSelect), field("Price (baht)", newPrice));
    if (start && data.menu.some((item) => item.id === start)) dishSelect.value = start;

    const name = el("input");
    name.maxLength = 120; name.placeholder = "e.g. Pad Kra Pao Moo";
    const variant = el("input");
    variant.maxLength = 80; variant.placeholder = "Optional, e.g. large or with egg";
    const cuisine = select(data.choices.cuisines, "Choose food type");
    const category = select(data.choices.categories, "Choose kind of dish");
    const dishPrice = priceInput();
    dishFields.append(field("Dish name", name), field("Size or option", variant),
      field("Food type", cuisine), field("Kind of dish", category), field("Price (baht)", dishPrice));

    const buttons = [["price_change", "Price changed or missing"], ["new_dish", "New dish"]].map(([value, text]) => {
      const button = el("button", text, "kind");
      button.type = "button";
      button.setAttribute("role", "radio");
      if (value === "price_change" && !data.menu.length) button.disabled = true;
      button.addEventListener("click", () => { kind = value; paint(); });
      kinds.append(button);
      return [value, button];
    });
    const paint = () => {
      buttons.forEach(([value, button]) => button.setAttribute("aria-checked", String(value === kind)));
      priceFields.hidden = kind !== "price_change";
      dishFields.hidden = kind !== "new_dish";
    };
    paint();

    const error = el("p", null, "report-error");
    error.setAttribute("role", "alert");
    error.hidden = true;
    const showError = (message) => { error.textContent = message; error.hidden = !message; };

    const sendButton = el("button", "Send report", "primary");
    sendButton.type = "submit";
    const cancel = el("button", "Cancel");
    cancel.type = "button";
    cancel.addEventListener("click", () => { formOpen = false; notice = null; render(data); });
    const row = el("div", null, "report-buttons");
    row.append(cancel, sendButton);

    box.addEventListener("submit", async (event) => {
      event.preventDefault();
      showError("");
      let payload;
      if (kind === "price_change") {
        if (!dishSelect.value) { showError("Choose the dish whose price changed."); return; }
        if (!/^\d+$/.test(newPrice.value) || Number(newPrice.value) < 1) { showError("Enter the price in whole baht, more than 0."); return; }
        payload = { kind, menu_item_id: dishSelect.value, price: Number(newPrice.value) };
      } else {
        if (!name.value.trim()) { showError("Enter the dish name."); return; }
        if (!cuisine.value) { showError("Choose the food type."); return; }
        if (!category.value) { showError("Choose the kind of dish."); return; }
        if (!/^\d+$/.test(dishPrice.value) || Number(dishPrice.value) < 1) { showError("Enter the price in whole baht, more than 0."); return; }
        payload = { kind, dish: name.value, variant: variant.value, cuisine: cuisine.value,
          category: category.value, price: Number(dishPrice.value) };
      }
      sendButton.disabled = true;
      formOpen = false;
      if (!(await send("/api/reports/submit", payload))) {
        formOpen = true;
        sendButton.disabled = false;
      }
    });
    box.append(el("p", "What changed?", "report-question"), kinds, priceFields, dishFields, error, row);
    return box;
  }

  function render(body) {
    data = body;
    section.hidden = false;
    const intro = el("p", `Saw a new price or a new dish? Report it. The menu changes after ${data.needed} people confirm the same thing.`, "report-intro");
    const parts = [el("h3", "Menu updates"), intro];
    if (!data.changes_saved) parts.push(el("p", "Demo mode: confirmed changes are not saved to the menu.", "report-demo"));
    if (notice) {
      const message = el("p", notice.text, notice.ok ? "report-notice" : "report-error");
      message.setAttribute("role", notice.ok ? "status" : "alert");
      parts.push(message);
    }
    parts.push(pendingList());
    if (!data.can_vote) {
      parts.push(el("p", "Menu changes are confirmed by owner-approved contributors.", "report-empty"));
    } else if (formOpen) {
      parts.push(form());
    } else {
      const open = el("button", "Report a menu change", "report-open");
      open.type = "button";
      open.addEventListener("click", () => { formOpen = true; notice = null; render(data); });
      parts.push(open);
    }
    section.replaceChildren(...parts);
    addPriceLinks();
  }

  // Open the report form with one dish already chosen, then jump to the price box.
  function openPriceForm(menuItemId) {
    if (!data || !data.can_vote) return;
    preset = menuItemId;
    formOpen = true;
    notice = null;
    render(data);
    const price = section.querySelector(".report-form input[type=number]");
    if (price) {
      section.querySelector(".report-form").scrollIntoView({ block: "center", behavior: "smooth" });
      price.focus({ preventScroll: true });
    }
  }

  function priceLink(menuItemId, text) {
    const link = el("button", text, "add-price");
    link.type = "button";
    link.addEventListener("click", () => openPriceForm(menuItemId));
    return link;
  }

  // Dishes with no price get a link for logged-in users. The price still needs confirmations.
  function addPriceLinks() {
    if (!data || !data.logged_in || !data.can_vote) return;
    const unpriced = new Set(data.menu.filter((item) => item.price_thb == null).map((item) => item.id));
    document.querySelectorAll("#menu-list .menu-row[data-menu-item-id]").forEach((row) => {
      const price = row.lastElementChild;
      if (!unpriced.has(row.dataset.menuItemId) || !price || price.textContent || price.querySelector(".add-price")) return;
      price.append(priceLink(row.dataset.menuItemId, "Add price"));
    });
    const meal = document.querySelector("#detail-content .selected-meal[data-menu-item-id]");
    const copy = meal && meal.querySelector(".selected-meal-copy");
    if (copy && unpriced.has(meal.dataset.menuItemId) && !copy.querySelector(".add-price")) {
      const line = el("p", null, "add-price-line");
      line.append(priceLink(meal.dataset.menuItemId, "Know the price? Add it"));
      copy.append(line);
    }
  }

  document.addEventListener("wswe:restaurant", (event) => {
    restaurantId = event.detail && event.detail.id ? event.detail.id : null;
    load();
  });
})();
