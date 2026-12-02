(() => {
  const GUEST_KEY = "wswe_guest";
  const box = document.getElementById("account");
  if (!box) return;

  function isGuest() {
    try { return localStorage.getItem(GUEST_KEY) === "1"; } catch (error) { return true; }
  }

  function forgetGuest() {
    try { localStorage.removeItem(GUEST_KEY); } catch (error) {}
  }

  function render(user) {
    box.replaceChildren();
    const name = document.createElement("span");
    name.className = "account-name";
    if (user) {
      name.append("Hi, ");
      const strong = document.createElement("strong");
      strong.textContent = user.username;
      name.append(strong);
      const logout = document.createElement("button");
      logout.type = "button";
      logout.textContent = "Log out";
      logout.addEventListener("click", async () => {
        logout.disabled = true;
        try { await fetch("/api/auth/logout", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }); } catch (error) {}
        forgetGuest();
        location.replace("/login.html");
      });
      box.append(name, logout);
    } else {
      name.textContent = "Browsing as guest";
      const login = document.createElement("a");
      login.href = "/login.html";
      login.textContent = "Log in";
      login.addEventListener("click", forgetGuest);
      box.append(name, login);
    }
  }

  fetch("/api/auth/me", { cache: "no-store" })
    .then((response) => (response.ok ? response.json() : { user: null, unavailable: true }))
    .then((body) => {
      if (!body.user && !body.unavailable && !isGuest()) {
        location.replace("/login.html");
        return;
      }
      render(body.user);
    })
    .catch(() => render(null));
})();
