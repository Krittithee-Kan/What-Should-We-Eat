const GUEST_KEY = "wswe_guest";
const $ = (id) => document.getElementById(id);
let mode = "login";

function remember(key, value) {
  try {
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, value);
  } catch (error) {}
}

function setMode(next) {
  mode = next;
  const signup = mode === "signup";
  $("tab-login").setAttribute("aria-selected", String(!signup));
  $("tab-signup").setAttribute("aria-selected", String(signup));
  $("auth-title").textContent = signup ? "Create your account" : "Welcome back";
  $("auth-lead").textContent = signup
    ? "Make an account so you can leave reviews and stars later."
    : "Log in to your account.";
  $("submit").textContent = signup ? "Create account" : "Log in";
  $("confirm-row").hidden = !signup;
  $("username-hint").hidden = !signup;
  $("password-hint").hidden = !signup;
  $("password").autocomplete = signup ? "new-password" : "current-password";
  showError("");
}

function showError(message, fieldId) {
  $("auth-error").textContent = message;
  $("auth-error").hidden = !message;
  ["username", "password", "confirm"].forEach((id) => {
    $(id).setAttribute("aria-invalid", String(id === fieldId));
  });
}

function goToApp() {
  location.replace("/");
}

async function submit(event) {
  event.preventDefault();
  const username = $("username").value.trim();
  const password = $("password").value;
  if (!username) return showError("Please enter your username.", "username");
  if (!password) return showError("Please enter your password.", "password");
  if (mode === "signup" && password !== $("confirm").value) {
    return showError("The two passwords do not match.", "confirm");
  }
  $("submit").disabled = true;
  try {
    const response = await fetch(mode === "signup" ? "/api/auth/signup" : "/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    });
    const body = await response.json();
    if (!response.ok) {
      showError(body.error || "Something went wrong. Please try again.");
      return;
    }
    remember(GUEST_KEY, null);
    goToApp();
  } catch (error) {
    showError("Could not reach the server. Is it running?");
  } finally {
    $("submit").disabled = false;
  }
}

async function start() {
  $("tab-login").addEventListener("click", () => setMode("login"));
  $("tab-signup").addEventListener("click", () => setMode("signup"));
  $("auth-form").addEventListener("submit", submit);
  $("guest").addEventListener("click", () => {
    remember(GUEST_KEY, "1");
    goToApp();
  });
  try {
    const response = await fetch("/api/auth/me", { cache: "no-store" });
    const body = await response.json();
    if (body.user) {
      goToApp();
      return;
    }
    $("demo-notice").hidden = body.accounts_saved !== false;
  } catch (error) {}
}

start();
