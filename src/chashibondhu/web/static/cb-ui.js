/* UI helpers: show / hide password, password-again check. No data is sent anywhere. */
(function () {
  "use strict";
  document.querySelectorAll("[data-cb-eye]").forEach(function (b) {
    var input = document.getElementById(b.getAttribute("data-cb-eye"));
    if (!input) return;
    b.addEventListener("click", function () {
      var show = input.type === "password";
      input.type = show ? "text" : "password";
      b.setAttribute("aria-pressed", show ? "true" : "false");
      var i = b.querySelector("i"); if (i) i.className = "fa-solid " + (show ? "fa-eye-slash" : "fa-eye");
      input.focus();
    });
  });
  /* password-again check while typing (the server checks again) */
  document.querySelectorAll("[data-cb-same]").forEach(function (p2) {
    var p1 = document.getElementById(p2.getAttribute("data-cb-same"));
    function check() {
      var en = document.documentElement.getAttribute("data-lang") === "en";
      p2.setCustomValidity(p2.value && p1 && p2.value !== p1.value ? (en ? "Passwords do not match." : "দুটি পাসওয়ার্ড মেলেনি।") : "");
    }
    p2.addEventListener("input", check); if (p1) p1.addEventListener("input", check);
  });
})();

/* ===== interactive footer: copy buttons, collapsible columns on phones, back to top ===== */
(function () {
  "use strict";
  var isEn = function () { return window.cbLang ? window.cbLang() === "en" : false; };

  /* copy phone / email */
  document.addEventListener("click", function (e) {
    var b = e.target.closest("[data-cb-copy]"); if (!b) return;
    var text = b.getAttribute("data-cb-copy");
    var done = function () {
      b.classList.add("is-done");
      var i = b.querySelector("i"); if (i) i.className = "fa-solid fa-check";
      if (window.cbToast) window.cbToast(isEn() ? "Copied" : "কপি হয়েছে");
      setTimeout(function () { b.classList.remove("is-done"); if (i) i.className = "fa-solid fa-copy"; }, 1600);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(done, function () {});
    else { var t = document.createElement("textarea"); t.value = text; document.body.appendChild(t); t.select();
           try { document.execCommand("copy"); done(); } catch (x) {} t.remove(); }
  });

  /* footer columns: closed on phones, open on desktop (they stay open if JS is off) */
  var cols = document.querySelectorAll(".cb-foot-col");
  var mq = window.matchMedia("(min-width: 900px)");
  var sync = function () { cols.forEach(function (d) { d.open = mq.matches; }); };
  sync();
  if (mq.addEventListener) mq.addEventListener("change", sync);

  /* back to top */
  document.querySelectorAll("[data-cb-top]").forEach(function (a) {
    a.addEventListener("click", function (e) {
      e.preventDefault();
      var calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      window.scrollTo({ top: 0, behavior: calm ? "auto" : "smooth" });
    });
  });
})();
