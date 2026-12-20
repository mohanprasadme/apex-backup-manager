/* Apex – reset password page */
(() => {
  "use strict";
  const $ = s => document.querySelector(s);
  const token = new URLSearchParams(location.search).get("token") || "";
  // keep the token out of the address bar / history once read
  history.replaceState(null, "", "/reset");
  const form = $("#resetForm"), btn = $("#resetBtn"), errBox = $("#resetError");

  function bad(msg) {
    $("#resetFields").hidden = true;
    $("#resetSub").textContent = "This link can't be used.";
    const b = $("#resetBad"); b.innerHTML = `${msg} <br><br><a class="link" href="/login#forgot">Request a new link</a>`; b.hidden = false;
  }

  (async () => {
    if (!token) return bad("The reset link is incomplete.");
    try {
      const res = await fetch("/api/auth/reset/check?token=" + encodeURIComponent(token));
      const data = await res.json().catch(() => ({}));
      if (!res.ok) return bad(data.error || "This reset link is invalid or has expired.");
      $("#resetSub").textContent = `Choose a new password for ${data.username}.`;
      $("#resetFields").hidden = false;
      $("#newPw").focus();
    } catch (e) { bad("Cannot reach the server."); }
  })();

  form.addEventListener("submit", async e => {
    e.preventDefault();
    errBox.classList.remove("show");
    const pw = $("#newPw").value, pw2 = $("#newPw2").value;
    const fail = msg => { errBox.textContent = msg; errBox.classList.add("show"); form.classList.remove("shake"); void form.offsetWidth; form.classList.add("shake"); };
    if (pw.length < 8 || !/[A-Za-z]/.test(pw) || !/\d/.test(pw)) return fail("Password must be at least 8 characters and include letters and numbers.");
    if (pw !== pw2) return fail("The two passwords do not match.");
    btn.classList.add("loading");
    try {
      const res = await fetch("/api/auth/reset", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ token, password: pw }) });
      const data = await res.json().catch(() => ({}));
      if (res.status === 410) return bad(data.error);
      if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
      btn.classList.remove("loading"); btn.classList.add("success");
      btn.querySelector(".label").textContent = "Password saved";
      setTimeout(() => location.replace("/login?reset=done&u=" + encodeURIComponent(data.username)), 900);
    } catch (err) {
      fail(err.message === "Failed to fetch" ? "Cannot reach the server." : err.message);
    } finally { btn.classList.remove("loading"); }
  });
})();
