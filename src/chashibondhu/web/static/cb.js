/* ChashiBondhu shared page script: language + theme switches, mobile menu (top button + bottom bar), toast. */
(function () {
  "use strict";
  var root = document.documentElement;
  function save(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* private mode */ } }

  function syncPlaceholders() {
    var lang = root.getAttribute("data-lang") || "bn";
    document.querySelectorAll("[data-ph-bn]").forEach(function (el) {
      el.setAttribute("placeholder", lang === "en" ? el.getAttribute("data-ph-en") : el.getAttribute("data-ph-bn"));
    });
  }
  function syncThemeIcon() {
    var dark = root.getAttribute("data-theme") === "dark";
    document.querySelectorAll("[data-cb-theme-icon]").forEach(function (i) {
      i.className = dark ? "fa-solid fa-sun" : "fa-solid fa-moon";
    });
    document.querySelectorAll("[data-cb-theme]").forEach(function (b) { b.setAttribute("aria-pressed", String(dark)); });
    /* the drawer button names the mode it switches TO */
    document.querySelectorAll("[data-cb-theme-txt]").forEach(function (el) {
      el.innerHTML = dark ? '<span class="lang-bn">আলো রং</span><span class="lang-en">Light colours</span>'
                          : '<span class="lang-bn">অন্ধকার রং</span><span class="lang-en">Dark colours</span>';
    });
  }
  /* the phone menu: one state (open or closed) shared by the ☰ in the header and "মেনু" in the bottom bar */
  var opener = null;
  function drawerOpen() { var d = document.getElementById("cbDrawer"); return !!(d && d.classList.contains("open")); }
  function setDrawer(open, from) {
    var d = document.getElementById("cbDrawer");
    if (!d) return;
    d.classList.toggle("open", open);
    document.body.classList.toggle("cb-menu-open", open);   /* stops the page behind from scrolling */
    document.querySelectorAll("[data-cb-burger]").forEach(function (b) {
      b.setAttribute("aria-expanded", String(open));
      var i = b.querySelector("i"); if (i) i.className = open ? "fa-solid fa-xmark" : "fa-solid fa-bars";
    });
    if (open) {
      opener = from || null;
      d.scrollTop = 0;
      var first = d.querySelector('a[aria-current="page"]') || d.querySelector("a, button");
      if (first) first.focus();                               /* keyboard users land inside the menu, on the current page */
    } else if (from === "esc" && opener && opener.offsetParent !== null) {
      opener.focus();                                        /* Escape returns to the button that opened it */
    }
  }

  window.cbLang = function () { return root.getAttribute("data-lang") === "en" ? "en" : "bn"; };
  window.cbNum = function (n) {
    var s = String(n);
    return window.cbLang() === "bn" ? s.replace(/[0-9]/g, function (d) { return "০১২৩৪৫৬৭৮৯"[d]; }) : s;
  };
  window.cbToast = function (msg, bad) {
    var t = document.createElement("div");
    t.className = "cb-toast" + (bad ? " bad" : "");
    t.setAttribute("role", "status");
    t.textContent = msg;
    document.body.appendChild(t);
    setTimeout(function () { t.remove(); }, 2600);
  };

  document.addEventListener("click", function (e) {
    var b = e.target.closest("[data-cb-lang]");
    if (b) {
      var next = window.cbLang() === "bn" ? "en" : "bn";
      root.setAttribute("data-lang", next); root.setAttribute("lang", next); save("cb_lang", next);
      syncPlaceholders();
      document.dispatchEvent(new CustomEvent("cb:lang", { detail: next }));
      return;
    }
    if (e.target.closest("[data-cb-theme]")) {
      var t = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", t); save("cb_theme", t); syncThemeIcon();
      return;
    }
    var burger = e.target.closest("[data-cb-burger]");
    if (burger) {
      setDrawer(!drawerOpen(), burger);
      return;
    }
    /* a click outside the open menu closes it; choosing a link inside it closes it too (the page then changes) */
    if (drawerOpen()) {
      var inMenu = e.target.closest("#cbDrawer");
      if (!inMenu || e.target.closest("#cbDrawer a")) setDrawer(false);
    }
    // close open dropdown menus when clicking elsewhere
    document.querySelectorAll("details.cb-menu[open]").forEach(function (m) {
      if (!m.contains(e.target)) m.removeAttribute("open");
    });
  });
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    document.querySelectorAll("details.cb-menu[open]").forEach(function (m) { m.removeAttribute("open"); });
    if (drawerOpen()) setDrawer(false, "esc");
  });
  /* the menu belongs to phones and tablets: close it when the screen becomes wide (rotate, resize) */
  if (window.matchMedia) {
    var wide = window.matchMedia("(min-width: 980px)");
    var onWide = function () { if (wide.matches && drawerOpen()) setDrawer(false); };
    if (wide.addEventListener) wide.addEventListener("change", onWide); else if (wide.addListener) wide.addListener(onWide);
  }
  /* coming back with the Back button must not show a menu that was left open */
  window.addEventListener("pageshow", function () { if (drawerOpen()) setDrawer(false); });

  syncPlaceholders();
  syncThemeIcon();
})();
