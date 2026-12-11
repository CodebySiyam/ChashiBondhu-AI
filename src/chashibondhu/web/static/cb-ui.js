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
