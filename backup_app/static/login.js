/* Apex – login page */
(() => {
  "use strict";
  const $ = s => document.querySelector(s);
  let botNo = () => {}, botYay = () => {}, botHop = () => {};
  const form = $("#loginForm"), btn = $("#submitBtn"), errBox = $("#error");

  // ---- show / hide password
  $("#togglePw").onclick = () => {
    const pw = $("#password"), show = pw.type === "password";
    pw.type = show ? "text" : "password";
    $("#togglePw").classList.toggle("on", show);
    $("#togglePw").setAttribute("aria-label", show ? "Hide password" : "Show password");
    pw.focus();
  };

  // ---- caps lock hint
  $("#password").addEventListener("keyup", e => {
    if (e.getModifierState) $("#capsWarn").classList.toggle("show", e.getModifierState("CapsLock"));
  });

  function showError(msg) {
    errBox.textContent = msg;
    errBox.classList.remove("ok"); errBox.classList.add("show");
    form.classList.remove("shake"); void form.offsetWidth; form.classList.add("shake");
    botNo();
  }

  form.addEventListener("submit", async e => {
    e.preventDefault();
    errBox.classList.remove("show");
    const username = $("#username").value.trim(), password = $("#password").value;
    if (!username) return showError("Enter your employee number.");
    btn.classList.add("loading"); btn.querySelector(".label").textContent = "Signing in…";
    try {
      const res = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password, remember: $("#remember").checked }),
      });
      const data = await res.json().catch(() => ({}));
      if (data.code === "no_password") {
        // first sign-in: no password yet -> straight to the "email me a link" panel
        btn.classList.remove("loading"); btn.querySelector(".label").textContent = "Sign in";
        showPanel(true);
        const n = $("#forgotNotice");
        n.textContent = "You haven't set a password yet. Click \u201cSend reset link\u201d and we'll email you a link to set one.";
        n.hidden = false;
        return;
      }
      if (!res.ok) throw new Error(data.error || `Sign-in failed (${res.status})`);
      btn.classList.remove("loading"); btn.classList.add("success");
      btn.querySelector(".label").textContent = "Welcome, " + data.user;
      botYay();
      document.body.classList.add("leaving");
      setTimeout(() => location.replace("/"), 1000);
    } catch (err) {
      btn.classList.remove("loading"); btn.querySelector(".label").textContent = "Sign in";
      showError(err.message === "Failed to fetch" ? "Cannot reach the server." : err.message);
      $("#password").select();
    }
  });

  // ---- forgot password
  const ff = $("#forgotForm"), fBtn = $("#forgotBtn"), fErr = $("#forgotError");
  const rf = $("#registerForm");
  function showPanel(forgot) {
    form.hidden = forgot; ff.hidden = !forgot; rf.hidden = true;
    form.classList.add("swap"); ff.classList.add("swap"); botHop();
    if (forgot) {
      $("#forgotFields").hidden = false; $("#forgotDone").hidden = true; fErr.classList.remove("show");
      $("#forgotNotice").hidden = true;
      $("#forgotLogin").value = $("#username").value.trim();
      setTimeout(() => $("#forgotLogin").focus(), 30);
    } else setTimeout(() => $("#username").focus(), 30);
  }
  $("#forgotLink").onclick = e => { e.preventDefault(); showPanel(true); };
  $("#backToLogin").onclick = e => { e.preventDefault(); showPanel(false); };
  ff.addEventListener("submit", async e => {
    e.preventDefault();
    fErr.classList.remove("show");
    const login = $("#forgotLogin").value.trim();
    const fail = msg => { fErr.textContent = msg; fErr.classList.add("show"); ff.classList.remove("shake"); void ff.offsetWidth; ff.classList.add("shake"); botNo(); };
    if (!login) return fail("Enter your employee number.");
    fBtn.classList.add("loading");
    try {
      const res = await fetch("/api/auth/forgot", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ login }) });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
      $("#forgotFields").hidden = true;
      const done = $("#forgotDone");
      done.textContent = data.message + " Check your inbox (and spam folder). The link expires in 30 minutes.";
      done.hidden = false;
      botYay();
    } catch (err) {
      fail(err.message === "Failed to fetch" ? "Cannot reach the server." : err.message);
    } finally { fBtn.classList.remove("loading"); }
  });
  // ---- create your own account (always an Operator)
  function showRegister() {
    form.hidden = true; ff.hidden = true; rf.hidden = false; rf.classList.add("swap"); botHop();
    $("#regError").classList.remove("show");
    if (!$("#regUser").value) $("#regUser").value = $("#username").value.trim();
    setTimeout(() => $("#regUser").focus(), 30);
  }
  $("#toRegister").onclick = e => { e.preventDefault(); showRegister(); };
  $("#regToLogin").onclick = e => { e.preventDefault(); showPanel(false); };
  rf.addEventListener("submit", async e => {
    e.preventDefault();
    const rErr = $("#regError"), rBtn = $("#regBtn");
    rErr.classList.remove("show");
    const fail = msg => { rErr.textContent = msg; rErr.classList.add("show"); rf.classList.remove("shake"); void rf.offsetWidth; rf.classList.add("shake"); botNo(); };
    const body = { username: $("#regUser").value.trim(), email: $("#regEmail").value.trim(), password: $("#regPw").value };
    if (!body.username) return fail("Enter your employee number.");
    if (!body.email) return fail("Enter your work email address.");
    if (body.password !== $("#regPw2").value) return fail("The two passwords don't match.");
    rBtn.classList.add("loading");
    try {
      const res = await fetch("/api/auth/register", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.error || `Sign-up failed (${res.status})`);
      rBtn.classList.remove("loading"); rBtn.classList.add("success");
      rBtn.querySelector(".label").textContent = "Welcome, " + data.user;
      botYay();
      document.body.classList.add("leaving");
      setTimeout(() => location.replace("/"), 1000);
    } catch (err) {
      rBtn.classList.remove("loading");
      fail(err.message === "Failed to fetch" ? "Cannot reach the server." : err.message);
    }
  });
  let signupOn = false;
  fetch("/api/auth/options").then(r => r.json()).then(o => {
    signupOn = !!o.signup;
    $("#signupLine").hidden = !signupOn;
    if (signupOn && location.hash === "#register") showRegister();
  }).catch(() => {});

  if (location.hash === "#forgot") showPanel(true);
  const qs = new URLSearchParams(location.search);
  if (qs.get("reset") === "done") {
    errBox.textContent = "Password changed. Sign in with your new password.";
    errBox.classList.add("show", "ok");
    if (qs.get("u")) $("#username").value = qs.get("u");
  }

  // ---- the Apex robot
  const bot = $("#bot"), duo = $("#duo"), eyes = document.querySelector("#bot .eyes");
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const pwInputs = ["#password", "#regPw", "#regPw2"].map(s => $(s));
  function syncPeek() {
    const a = document.activeElement;
    const typing = pwInputs.includes(a);
    bot.classList.toggle("peek", typing);
    bot.classList.toggle("peek-open", typing && a.type === "text");
  }
  document.addEventListener("focusin", syncPeek);
  document.addEventListener("focusout", () => setTimeout(syncPeek, 0));
  $("#togglePw").addEventListener("click", () => setTimeout(syncPeek, 0));
  // eyes follow the pointer (or the field being typed in)
  function look(x, y) {
    const r = bot.getBoundingClientRect(), cx = r.left + r.width * .5, cy = r.top + r.height * .22;
    const dx = x - cx, dy = y - cy, d = Math.hypot(dx, dy) || 1;
    eyes.style.transform = `translate(${(dx / d) * Math.min(6, d / 30)}px, ${(dy / d) * Math.min(4, d / 40)}px)`;
  }
  window.addEventListener("mousemove", e => look(e.clientX, e.clientY));
  document.addEventListener("input", e => {
    if (e.target.matches?.("input")) { const r = e.target.getBoundingClientRect(); look(r.left + Math.min(r.width, 60 + e.target.value.length * 8), r.top + r.height / 2); }
  });
  function act(cls, ms) {
    bot.classList.remove(cls); void bot.offsetWidth; bot.classList.add(cls);
    if (ms) setTimeout(() => bot.classList.remove(cls), ms);
  }
  botNo = () => act("no", 650);
  botYay = () => { bot.classList.remove("peek", "peek-open"); act("yay"); };
  botHop = () => act("hop", 420);
  // entrance: walk in pushing the form, then lean on it with arms crossed
  if (still) bot.classList.add("lean");
  else {
    duo.classList.add("enter"); bot.classList.add("walk", "push");
    setTimeout(() => { bot.classList.remove("walk", "push"); bot.classList.add("lean"); }, 2150);
  }
})();
