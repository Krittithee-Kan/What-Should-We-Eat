(() => {
  const MAX = 500;
  const list = document.getElementById("my-list");
  const summary = document.getElementById("my-summary");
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
    wrap.append(el("span", "★".repeat(rating)), el("span", "★".repeat(5 - rating), "star-off"));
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

  function showGuest() {
    summary.replaceChildren();
    const link = el("a", "Log in");
    link.href = "/login.html";
    link.addEventListener("click", () => { try { localStorage.removeItem("wswe_guest"); } catch (error) {} });
    summary.append(link, " to see and edit your reviews.");
    list.replaceChildren();
  }

  async function load() {
    try {
      data = await request("/api/reviews/mine");
      render();
    } catch (error) {
      if (error.status === 401) showGuest();
      else { summary.textContent = error.message; list.replaceChildren(); }
    }
  }

  function render() {
    summary.textContent = data.count
      ? `${data.username}, you have reviewed ${data.count} ${data.count === 1 ? "restaurant" : "restaurants"}.`
      : `${data.username}, you haven't reviewed any restaurants yet.`;
    list.replaceChildren();
    if (!data.count) {
      const empty = el("div", null, "empty-state");
      const link = el("a", "Open a restaurant on the map");
      link.href = "/";
      empty.append(link, " and give it some stars.");
      list.append(empty);
      return;
    }
    data.reviews.forEach((review, index) => list.append(card(review, index)));
  }

  function heading(review) {
    const title = el("h2", review.restaurant_name);
    if (review.branch_name) title.append(" ", el("span", review.branch_name, "branch"));
    return title;
  }

  function card(review, index) {
    const item = el("article", null, "my-review");
    const meta = el("p", null, "meta");
    const when = el("time", `Updated ${dateText(review.updated_at)}`);
    when.dateTime = review.updated_at;
    meta.append(starText(review.rating), when);
    item.append(heading(review), meta);
    item.append(review.comment ? el("p", review.comment, "comment") : el("p", "No comment, stars only.", "no-comment"));

    const actions = el("div", null, "actions");
    if (review.available) {
      const edit = el("button", "Edit", "primary");
      edit.type = "button";
      edit.addEventListener("click", () => item.replaceWith(editor(review, index)));
      const map = el("a", "Show on map");
      map.href = `/?restaurant=${encodeURIComponent(review.restaurant_id)}`;
      actions.append(edit, map);
    } else {
      item.append(el("p", "This restaurant is no longer listed, so this review can't be edited. You can still delete it.", "note"));
    }
    const remove = el("button", "Delete", "danger");
    remove.type = "button";
    remove.addEventListener("click", async () => {
      if (!remove.classList.contains("confirming")) {
        remove.classList.add("confirming"); remove.textContent = "Click again to delete"; return;
      }
      remove.disabled = true;
      try { await request("/api/reviews/delete", { restaurant_id: review.restaurant_id }); await load(); }
      catch (error) { if (error.status === 401) showGuest(); else { remove.disabled = false; alertText(item, error.message); } }
    });
    actions.append(remove);
    item.append(actions);
    return item;
  }

  function alertText(container, message) {
    let box = container.querySelector(".review-error");
    if (!box) {
      box = el("p", null, "review-error");
      box.setAttribute("role", "alert");
      container.append(box);
    }
    box.textContent = message;
    box.hidden = !message;
  }

  function editor(review, index) {
    const item = el("article", null, "my-review");
    item.append(heading(review));
    const form = el("form", null, "editor");
    form.noValidate = true;
    const picker = el("fieldset", null, "star-picker");
    picker.append(el("legend", "Your stars"));
    let chosen = review.rating;
    const labels = [];
    const paint = (value) => labels.forEach((label, position) => label.classList.toggle("on", position < value));
    for (let value = 1; value <= 5; value += 1) {
      const id = `my-star-${index}-${value}`;
      const input = el("input");
      input.type = "radio"; input.name = `rating-${index}`; input.value = String(value); input.id = id;
      input.checked = value === chosen;
      const label = el("label", "★");
      label.htmlFor = id;
      label.title = `${value} star${value === 1 ? "" : "s"}`;
      label.setAttribute("aria-label", label.title);
      input.addEventListener("change", () => { chosen = value; paint(chosen); });
      label.addEventListener("mouseenter", () => paint(value));
      label.addEventListener("mouseleave", () => paint(chosen));
      labels.push(label);
      picker.append(input, label);
    }
    paint(chosen);

    const comment = el("textarea");
    comment.maxLength = MAX;
    comment.placeholder = "Share what you liked (optional)";
    comment.setAttribute("aria-label", `Comment for ${review.restaurant_name}`);
    comment.value = review.comment || "";
    const count = el("span", `${comment.value.length}/${MAX}`, "count");
    comment.addEventListener("input", () => { count.textContent = `${comment.value.length}/${MAX}`; });

    const actions = el("div", null, "actions");
    const save = el("button", "Save changes", "primary");
    save.type = "submit";
    const cancel = el("button", "Cancel");
    cancel.type = "button";
    cancel.addEventListener("click", () => item.replaceWith(card(review, index)));
    actions.append(save, cancel);

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      save.disabled = true;
      alertText(form, "");
      try {
        await request("/api/reviews/save", { restaurant_id: review.restaurant_id, rating: chosen, comment: comment.value });
        await load();
      } catch (error) {
        if (error.status === 401) { showGuest(); return; }
        alertText(form, error.message);
        save.disabled = false;
      }
    });
    form.append(picker, comment, count, actions);
    item.append(form);
    setTimeout(() => comment.focus(), 0);
    return item;
  }

  load();
})();
