(() => {
  const GUEST_KEY = "wswe_guest";
  const box = document.getElementById("account");
  if (!box) return;
  const settings = document.getElementById("settings");
  const settingsButton = document.getElementById("settings-open");
  const settingsPanel = document.getElementById("settings-panel");
  const logoutRow = document.getElementById("settings-logout-row");
  const logout = document.getElementById("settings-logout");
  const manageButton = document.getElementById("manage-open");
  manageButton.hidden = true;

  function setSettingsOpen(open, returnFocus = false) {
    settingsPanel.hidden = !open;
    settingsButton.setAttribute("aria-expanded", String(open));
    if (returnFocus) settingsButton.focus();
  }

  settingsButton.addEventListener("click", () => setSettingsOpen(settingsPanel.hidden));
  document.getElementById("settings-location").addEventListener("click", () => setSettingsOpen(false, true));
  document.getElementById("manage-open").addEventListener("click", () => setSettingsOpen(false, true), { capture: true });
  settingsButton.addEventListener("keydown", (event) => {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setSettingsOpen(true);
      settingsPanel.querySelector("button").focus();
    }
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !settingsPanel.hidden) {
      event.preventDefault();
      setSettingsOpen(false, true);
    }
  });
  document.addEventListener("pointerdown", (event) => {
    if (!settings.contains(event.target)) setSettingsOpen(false);
  });
  settings.addEventListener("focusout", (event) => {
    if (!settings.contains(event.relatedTarget)) setSettingsOpen(false);
  });

  function isGuest() {
    try { return localStorage.getItem(GUEST_KEY) === "1"; } catch (error) { return true; }
  }

  function forgetGuest() {
    try { localStorage.removeItem(GUEST_KEY); } catch (error) {}
  }

  logout.addEventListener("click", async () => {
    logout.disabled = true;
    try { await fetch("/api/auth/logout", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }); } catch (error) {}
    forgetGuest();
    location.replace("/login.html");
  });

  function render(user, canManage = false) {
    box.replaceChildren();
    logoutRow.hidden = !user;
    // The server requires login locally and administrator access when hosted.
    manageButton.hidden = !user || !canManage;
    const name = document.createElement("span");
    name.className = "account-name";
    if (user) {
      name.append("Hi, ");
      const strong = document.createElement("strong");
      strong.textContent = user.username;
      name.append(strong);
      box.append(name);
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
      render(body.user, body.can_manage);
    })
    .catch(() => render(null));
})();
