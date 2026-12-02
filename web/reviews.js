(() => {
  const section = document.getElementById("reviews-section");
  if (!section) return;
  const MAX = 500;
  let restaurantId = null;
  let version = 0;
  let data = null;

  const el = (tag, text, className) => {
    const node = document.createElement(tag);
    if (text != null) node.textContent = text;
    if (className) node.className = className;
    return node;
  };

  function starText(rating) {
    const wrap = el("span", null, "stars");
    wrap.setAttribute("aria-label", `${rating} out of 5 stars`);
    const full = Math.round(rating);
    wrap.append(el("span", "★".repeat(full)), el("span", "★".repeat(5 - full), "star-off"));
    return wrap;
  }

  function dateText(value) {
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? "" : date.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
  }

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
    if (!restaurantId) { section.hidden = true; return; }
    section.hidden = false;
    section.replaceChildren(el("h3", "Reviews"), el("p", "Loading reviews…", "review-empty"));
    try {
      const body = await request(`/api/reviews?restaurant_id=${encodeURIComponent(restaurantId)}`);
      if (current === version) render(body);
    } catch (error) {
      if (current === version) section.replaceChildren(el("h3", "Reviews"), el("p", error.message, "review-error"));
    }
  }

  function summary() {
    const row = el("div", null, "review-summary");
    if (!data.count) { row.append("No reviews yet."); return row; }
    row.append(starText(data.average), el("strong", data.average.toFixed(1)),
      `· ${data.count} ${data.count === 1 ? "review" : "reviews"}`);
    return row;
  }

  function form() {
    const mine = data.my_review;
    const box = el("form", null, "review-form");
    box.noValidate = true;
    const picker = el("fieldset", null, "star-picker");
    picker.append(el("legend", mine ? "Your review" : "Rate this restaurant"));
    let chosen = mine ? mine.rating : 0;
    const labels = [];
    const paint = (value) => labels.forEach((label, index) => label.classList.toggle("on", index < value));
    for (let value = 1; value <= 5; value += 1) {
      const id = `review-star-${value}`;
      const input = el("input");
      input.type = "radio"; input.name = "rating"; input.value = String(value); input.id = id;
      input.checked = value === chosen;
      const label = el("label", "★");
      label.htmlFor = id;
      label.title = `${value} star${value === 1 ? "" : "s"}`;
      label.setAttribute("aria-label", label.title);
      input.addEventListener("change", () => { chosen = value; paint(chosen); showError(""); });
      label.addEventListener("mouseenter", () => paint(value));
      label.addEventListener("mouseleave", () => paint(chosen));
      labels.push(label);
      picker.append(input, label);
    }
    paint(chosen);

    const error = el("p", null, "review-error");
    error.setAttribute("role", "alert");
    error.hidden = true;
    const showError = (message) => { error.textContent = message; error.hidden = !message; };

    const comment = el("textarea");
    comment.maxLength = MAX;
    comment.placeholder = "Share what you liked (optional)";
    comment.setAttribute("aria-label", "Comment");
    comment.value = mine && mine.comment ? mine.comment : "";
    const count = el("span", `${comment.value.length}/${MAX}`, "count");
    comment.addEventListener("input", () => { count.textContent = `${comment.value.length}/${MAX}`; });

    const save = el("button", mine ? "Update review" : "Post review", "primary");
    save.type = "submit";
    const buttons = el("div", null, "buttons");
    buttons.append(save);
    if (mine) {
      const remove = el("button", "Delete", "danger");
      remove.type = "button";
      remove.addEventListener("click", async () => {
        if (!remove.classList.contains("confirming")) {
          remove.classList.add("confirming"); remove.textContent = "Click again to delete"; return;
        }
        remove.disabled = true;
        try { render(await request("/api/reviews/delete", { restaurant_id: restaurantId })); }
        catch (failure) { showError(failure.message); remove.disabled = false; }
      });
      buttons.append(remove);
    }
    const row = el("div", null, "form-row");
    row.append(count, buttons);

    box.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!chosen) { showError("Choose 1 to 5 stars."); return; }
      save.disabled = true;
      showError("");
      try {
        render(await request("/api/reviews/save", { restaurant_id: restaurantId, rating: chosen, comment: comment.value }));
      } catch (failure) {
        if (failure.status === 401) { load(); return; }
        showError(failure.message);
        save.disabled = false;
      }
    });
    box.append(picker, comment, error, row);
    return box;
  }

  function loginPrompt() {
    const box = el("p", null, "review-login");
    const link = el("a", "Log in");
    link.href = "/login.html";
    link.addEventListener("click", () => { try { localStorage.removeItem("wswe_guest"); } catch (error) {} });
    box.append(link, " to rate this restaurant and leave a comment.");
    return box;
  }

  function list() {
    const wrap = el("div", null, "review-list");
    data.reviews.forEach((review) => {
      const item = el("article", null, "review");
      const head = el("div", null, "review-head");
      const who = el("div");
      who.append(el("strong", review.mine ? `${review.username} (you)` : review.username), " ", starText(review.rating));
      const when = el("time", dateText(review.updated_at));
      when.dateTime = review.updated_at;
      head.append(who, when);
      item.append(head);
      if (review.comment) item.append(el("p", review.comment));
      wrap.append(item);
    });
    return wrap;
  }

  function render(body) {
    data = body;
    section.replaceChildren(el("h3", "Reviews"), summary(), data.logged_in ? form() : loginPrompt(), list());
  }

  document.addEventListener("wswe:restaurant", (event) => {
    restaurantId = event.detail && event.detail.id ? event.detail.id : null;
    load();
  });
})();
