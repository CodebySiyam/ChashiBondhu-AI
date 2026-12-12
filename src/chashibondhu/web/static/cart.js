/* ChashiBondhu cart: live cart-count badge, "Add to cart" without leaving the page, and "Buy now".
   Works on top of the existing /cart/add form post, so no server change is needed. */
(function () {
  "use strict";
  var body = document.body;
  if (!body) return;
  var KEY = "cb_cart_n";
  var enabled = body.getAttribute("data-cart") === "1";
  var onCartPage = location.pathname.replace(/\/+$/, "") === "/cart";
  var isBn = function () { return (window.cbLang ? window.cbLang() : "bn") === "bn"; };
  var num = function (n) { return window.cbNum ? window.cbNum(n) : String(n); };

  /* ---------- the badge ---------- */
  function paint(n, bump) {
    n = Math.max(0, parseInt(n, 10) || 0);
    document.querySelectorAll("[data-cb-cart-count]").forEach(function (el) {
      el.textContent = n > 99 ? num(99) + "+" : num(n);
      el.hidden = n === 0;
      el.setAttribute("data-n", String(n));
      if (bump) { el.classList.remove("is-bump"); void el.offsetWidth; el.classList.add("is-bump"); }
    });
    try { sessionStorage.setItem(KEY, String(n)); } catch (e) { /* private mode */ }
  }
  window.cbCartCount = paint;

  /* read the number of lines out of a /cart page (HTML text) */
  function countFrom(doc) { return doc.querySelectorAll(".cb-cardlist .cb-item").length; }
  function parse(html) { return new DOMParser().parseFromString(html, "text/html"); }

  function refresh() {
    return fetch("/cart", { credentials: "same-origin", headers: { "X-Requested-With": "fetch" } })
      .then(function (r) { return r.text(); })
      .then(function (t) { paint(countFrom(parse(t))); })
      .catch(function () { /* offline: keep the last number */ });
  }

  if (enabled) {
    var server = body.getAttribute("data-cart-n");
    if (onCartPage) {
      paint(document.querySelectorAll(".cb-cardlist .cb-item").length);
    } else if (server !== null && server !== "") {
      paint(server);
    } else {
      var cached = null; try { cached = sessionStorage.getItem(KEY); } catch (e) { /* ignore */ }
      if (cached !== null) paint(cached);
      refresh();
    }
  }

  /* ---------- add to cart / buy now ---------- */
  var busy = false;
  document.addEventListener("click", function (e) {
    var btn = e.target.closest("[data-cart-mode]");
    if (!btn) return;
    var form = btn.form || btn.closest("form");
    if (!form) return;
    if (form.checkValidity && !form.checkValidity()) return;    /* let the browser show its own message */
    e.preventDefault();
    if (busy) return;
    var mode = btn.getAttribute("data-cart-mode");              /* "add" or "buy" */
    busy = true; btn.disabled = true; btn.classList.add("is-busy");

    var done = function () { busy = false; btn.disabled = false; btn.classList.remove("is-busy"); };
    var fallback = function () { done(); form.submit(); };      /* no JS magic: plain form post */

    fetch(form.action, { method: "POST", body: new FormData(form), credentials: "same-origin",
                         headers: { "X-Requested-With": "fetch" }, redirect: "follow" })
      .then(function (r) { return r.text().then(function (t) { return { url: r.url, ok: r.ok, html: t }; }); })
      .then(function (res) {
        var doc = parse(res.html);
        var path = new URL(res.url, location.href).pathname.replace(/\/+$/, "");
        var bad = doc.querySelector(".cb-flash.bad");
        if (!res.ok || (bad && path !== "/cart") || (bad && !doc.querySelector(".cb-cardlist .cb-item"))) {
          done();
          window.cbToast && window.cbToast(bad ? bad.textContent.trim() : (isBn() ? "কার্টে যোগ করা যায়নি" : "Could not add to cart"), true);
          return;
        }
        if (path === "/cart") paint(countFrom(doc), true); else refresh();
        if (mode === "buy") { location.href = "/checkout"; return; }
        done();
        window.cbToast && window.cbToast(isBn() ? "কার্টে যোগ হয়েছে ✓" : "Added to cart ✓");
      })
      .catch(fallback);
  });
})();
