/* ChashiBondhu admin UI: sidebar search + collapsible groups, command palette (Ctrl/Cmd+K or "/"), alert badges,
   count-up numbers, chart tabs, greeting. Everything is optional: with no JS the plain pages still work. */
(function () {
  "use strict";
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var lang = function () { return window.cbLang ? window.cbLang() : "bn"; };
  var num = function (n) { return window.cbNum ? window.cbNum(n) : String(n); };
  var store = {
    get: function (k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set: function (k, v) { try { localStorage.setItem(k, v); } catch (e) { /* private mode */ } }
  };
  var reduce = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------- sidebar groups (remembered) ---------- */
  var closed = {};
  try { closed = JSON.parse(store.get("cb_adm_groups") || "{}"); } catch (e) { closed = {}; }
  $$("[data-adm-group]").forEach(function (g) {
    var key = g.getAttribute("data-adm-group"), btn = $(".cb-adm-gh", g);
    if (!btn) return;
    var setClosed = function (c) { g.classList.toggle("is-closed", c); btn.setAttribute("aria-expanded", String(!c)); };
    setClosed(!!closed[key] && !$('[aria-current="page"]', g));
    btn.addEventListener("click", function () {
      var c = !g.classList.contains("is-closed"); setClosed(c); closed[key] = c; store.set("cb_adm_groups", JSON.stringify(closed));
    });
  });

  /* ---------- sidebar search ---------- */
  var find = $("[data-adm-filter]");
  if (find) {
    var links = $$(".cb-adm-nav .cb-adm-link[href]");
    var none = $("[data-adm-nomatch]");
    var apply = function () {
      var q = find.value.trim().toLowerCase(), shown = 0;
      links.forEach(function (a) {
        var ok = !q || a.textContent.toLowerCase().indexOf(q) > -1;
        a.classList.toggle("is-filtered", !ok); if (ok) shown++;
      });
      $$("[data-adm-group]").forEach(function (g) {
        var any = !!$(".cb-adm-link:not(.is-filtered)", g);
        g.classList.toggle("is-filtered", !any);
        if (q && any) g.classList.remove("is-closed");
      });
      if (none) none.classList.toggle("is-on", !!q && !shown);
    };
    find.addEventListener("input", apply);
    find.addEventListener("keydown", function (e) {
      if (e.key === "Enter") { var first = links.filter(function (a) { return !a.classList.contains("is-filtered"); })[0]; if (first) location.href = first.href; }
      if (e.key === "Escape") { find.value = ""; apply(); find.blur(); }
    });
  }

  /* ---------- command palette ---------- */
  var pal = $("[data-adm-pal]");
  if (pal && typeof pal.showModal === "function") {
    var input = $("input", pal), list = $("[data-adm-pal-list]", pal), emptyMsg = $("[data-adm-pal-empty]", pal);
    var items = $$(".cb-adm-nav .cb-adm-link[href]").map(function (a) {
      return { href: a.getAttribute("href"), icon: ($("i", a) || {}).className || "fa-solid fa-arrow-right",
               label: ($(".cb-adm-lbl", a) || a).innerHTML, text: a.textContent.toLowerCase() };
    });
    items.push({ href: "/", icon: "fa-solid fa-globe", label: '<span class="lang-bn">ওয়েবসাইট দেখুন</span><span class="lang-en">View website</span>', text: "website home site ওয়েবসাইট হোম" });
    var cur = 0, shown = [];
    var render = function () {
      var q = input.value.trim().toLowerCase();
      shown = items.filter(function (it) { return !q || it.text.indexOf(q) > -1; });
      list.innerHTML = "";
      shown.forEach(function (it, i) {
        var li = document.createElement("li"), a = document.createElement("a");
        a.href = it.href; a.setAttribute("role", "option"); a.setAttribute("aria-selected", String(i === cur));
        a.innerHTML = '<i class="' + it.icon + '" aria-hidden="true"></i><span>' + it.label + '</span><i class="fa-solid fa-arrow-turn-down-left cb-pal-go" aria-hidden="true"></i>';
        a.addEventListener("mousemove", function () { if (cur !== i) { cur = i; mark(); } });
        li.appendChild(a); list.appendChild(li);
      });
      if (emptyMsg) emptyMsg.hidden = shown.length > 0;
    };
    var mark = function () {
      $$("a", list).forEach(function (a, i) { a.setAttribute("aria-selected", String(i === cur)); if (i === cur) a.scrollIntoView({ block: "nearest" }); });
    };
    var open = function () { cur = 0; input.value = ""; render(); pal.showModal(); input.focus(); };
    $$("[data-adm-open-pal]").forEach(function (b) { b.addEventListener("click", open); });
    input.addEventListener("input", function () { cur = 0; render(); });
    input.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown") { e.preventDefault(); cur = Math.min(cur + 1, shown.length - 1); mark(); }
      else if (e.key === "ArrowUp") { e.preventDefault(); cur = Math.max(cur - 1, 0); mark(); }
      else if (e.key === "Enter" && shown[cur]) { e.preventDefault(); location.href = shown[cur].href; }
    });
    pal.addEventListener("click", function (e) { if (e.target === pal) pal.close(); });   /* click on the dark area */
    document.addEventListener("keydown", function (e) {
      var tag = (e.target.tagName || "").toLowerCase(), typing = tag === "input" || tag === "textarea" || tag === "select" || e.target.isContentEditable;
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); pal.open ? pal.close() : open(); }
      else if (e.key === "/" && !typing && !pal.open) { e.preventDefault(); open(); }
    });
  } else {
    $$("[data-adm-open-pal]").forEach(function (b) { b.addEventListener("click", function () { if (find) find.focus(); }); });
  }

  /* ---------- alert badges in the sidebar (numbers come from the dashboard) ---------- */
  var paint = function (b) {
    $$("[data-badge]").forEach(function (el) {
      var v = parseInt(b[el.getAttribute("data-badge")], 10) || 0;
      el.textContent = num(v > 99 ? "99+" : v); el.hidden = v === 0;
    });
  };
  var lastBadges = null, paintKeep = paint;
  paint = function (b) { lastBadges = b; paintKeep(b); };
  document.addEventListener("cb:lang", function () { if (lastBadges) paintKeep(lastBadges); });
  var readBadges = function (doc) {
    var s = $("[data-adm-badges]", doc);
    return s ? { orders: +s.dataset.orders || 0, complaints: +s.dataset.complaints || 0, products: +s.dataset.products || 0 } : null;
  };
  var here = readBadges(document);
  if (here) { store.set("cb_adm_badges", JSON.stringify({ t: Date.now(), b: here })); paint(here); }
  else {
    var saved = null; try { saved = JSON.parse(store.get("cb_adm_badges") || "null"); } catch (e) { saved = null; }
    if (saved) paint(saved.b);
    if (!saved || Date.now() - saved.t > 120000) {
      fetch("/admin", { credentials: "same-origin", headers: { "X-Requested-With": "fetch" } })
        .then(function (r) { return r.ok ? r.text() : ""; })
        .then(function (h) {
          var b = h && readBadges(new DOMParser().parseFromString(h, "text/html"));
          if (b) { store.set("cb_adm_badges", JSON.stringify({ t: Date.now(), b: b })); paint(b); }
        }).catch(function () { /* keep what we have */ });
    }
  }

  /* ---------- count-up numbers ----------
     The server prints each number twice (a Bangla-digit span and an English-digit span, the language switch shows one).
     So we keep the ORIGINAL HTML and put it back at the end. (Putting back textContent glued "২১" and "21" together.) */
  $$("[data-count]").forEach(function (el) {
    var target = parseFloat(el.getAttribute("data-count")), finalHtml = el.innerHTML;
    if (reduce || isNaN(target) || target <= 0) return;
    var start = null, dur = 700;
    var step = function (ts) {
      if (start === null) start = ts;
      var p = Math.min((ts - start) / dur, 1), e = 1 - Math.pow(1 - p, 3);
      if (p < 1) { el.textContent = num(Math.round(target * e)); requestAnimationFrame(step); }
      else el.innerHTML = finalHtml;
    };
    el.textContent = num(0); requestAnimationFrame(step);
  });

  /* ---------- paged lists: any table / list with data-paged="N" is cut into pages of N rows ----------
     (the long lists the server does not cut itself: report tables, staff, announcements, a person's history ...)
     data-paged-search adds a small search box that filters the rows first. Pages: Previous 1 2 … 9 Next, "Showing 1–15 of 120". */
  var L = function (bn, en) { return lang() === "bn" ? bn : en; };
  $$("[data-paged]").forEach(function (box) {
    var size = parseInt(box.getAttribute("data-paged"), 10) || 10, isTable = box.tagName === "TABLE";
    var holder = isTable ? ($("tbody", box) || box) : box;
    var rows = $$(":scope > *", holder).filter(function (r) { return !r.hasAttribute("data-paged-skip"); });
    if (rows.length <= size) return;                                   /* a short list needs no pages */
    var texts = rows.map(function (r) { return r.textContent.toLowerCase(); });
    var anchor = isTable && box.parentElement && box.parentElement.style.overflowX ? box.parentElement : box;
    var q = "", page = 1, searchable = box.hasAttribute("data-paged-search");
    var bar = document.createElement("div"); bar.className = "cb-pgwrap";
    anchor.parentNode.insertBefore(bar, anchor.nextSibling);
    var search = null, input = null, sinfo = null;
    if (searchable) {
      search = document.createElement("div"); search.className = "cb-pgsearch";
      search.innerHTML = '<i class="fa-solid fa-magnifying-glass" aria-hidden="true"></i><input class="cb-input" type="search" autocomplete="off">';
      input = $("input", search); anchor.parentNode.insertBefore(search, anchor);
      input.addEventListener("input", function () { q = input.value.trim().toLowerCase(); page = 1; draw(); });
    }
    function items(cur, pages) {                                       /* 1 … 4 5 6 … 13 */
      var out = [], last = 0;
      for (var p = 1; p <= pages; p++) {
        if (p === 1 || p === pages || Math.abs(p - cur) <= 1 || (cur <= 3 && p <= 4) || (cur >= pages - 2 && p >= pages - 3)) {
          if (p - last > 1) out.push(0); out.push(p); last = p;
        }
      }
      return out;
    }
    function draw(keepScroll) {
      var hit = []; rows.forEach(function (r, i) { if (!q || texts[i].indexOf(q) > -1) hit.push(r); });
      var pages = Math.max(1, Math.ceil(hit.length / size)); page = Math.min(Math.max(page, 1), pages);
      var from = (page - 1) * size, to = from + size;
      rows.forEach(function (r) { r.classList.add("is-pg-off"); });
      hit.slice(from, to).forEach(function (r) { r.classList.remove("is-pg-off"); });
      if (input) input.placeholder = L("এই তালিকায় খুঁজুন…", "Search this list…");
      var h = '<p class="cb-pginfo" aria-live="polite">' + (hit.length
        ? L("মোট <b>" + num(hit.length) + "</b> টির মধ্যে <b>" + num(from + 1) + "–" + num(Math.min(to, hit.length)) + "</b> দেখানো হচ্ছে",
            "Showing <b>" + num(from + 1) + "–" + num(Math.min(to, hit.length)) + "</b> of <b>" + num(hit.length) + "</b>")
        : L("কিছু পাওয়া যায়নি।", "Nothing found.")) + "</p>";
      if (pages > 1) {
        h += '<nav class="cb-pager" aria-label="' + L("পৃষ্ঠা", "Pages") + '">' +
          '<button type="button" class="cb-pg-btn" data-pg="' + (page - 1) + '"' + (page === 1 ? ' aria-disabled="true" disabled' : "") + '><span class="cb-pg-arrow" aria-hidden="true">‹</span><span>' + L("আগের", "Previous") + "</span></button>" +
          '<ol class="cb-pg-nums">' + items(page, pages).map(function (p) {
            return p === 0 ? '<li class="cb-pg-gap" aria-hidden="true">…</li>'
              : '<li><button type="button" class="cb-pg-num" data-pg="' + p + '"' + (p === page ? ' aria-current="page"' : "") + ">" + num(p) + "</button></li>";
          }).join("") + "</ol>" +
          '<span class="cb-pg-mini" aria-hidden="true">' + L("পৃষ্ঠা", "Page") + " " + num(page) + " / " + num(pages) + "</span>" +
          '<button type="button" class="cb-pg-btn" data-pg="' + (page + 1) + '"' + (page === pages ? ' aria-disabled="true" disabled' : "") + "><span>" + L("পরের", "Next") + '</span><span class="cb-pg-arrow" aria-hidden="true">›</span></button></nav>';
      }
      bar.innerHTML = h;
      if (keepScroll) { var top = (search || anchor).getBoundingClientRect().top; if (top < 70) window.scrollBy({ top: top - 90, behavior: reduce ? "auto" : "smooth" }); }
    }
    bar.addEventListener("click", function (e) {
      var b = e.target.closest("[data-pg]"); if (!b || b.disabled) return;
      page = parseInt(b.getAttribute("data-pg"), 10) || 1; draw(true);
    });
    document.addEventListener("cb:lang", function () { draw(); });
    draw();
  });

  /* ---------- chart tabs (no JS = all charts shown) ---------- */
  $$("[data-adm-tabs]").forEach(function (box) {
    var charts = $$(".cb-chart", box); if (charts.length < 2) return;
    var bar = document.createElement("div"); bar.className = "cb-seg cb-adm-tablist"; bar.setAttribute("role", "tablist");
    charts.forEach(function (c, i) {
      var b = document.createElement("button"); b.type = "button"; b.setAttribute("role", "tab");
      b.innerHTML = $("h3", c).innerHTML; b.setAttribute("aria-selected", String(i === 0));
      b.addEventListener("click", function () {
        $$("button", bar).forEach(function (x, j) { x.setAttribute("aria-selected", String(j === i)); });
        charts.forEach(function (x, j) { x.classList.toggle("is-on", j === i); });
      });
      bar.appendChild(b);
    });
    charts[0].classList.add("is-on"); box.classList.add("is-tabbed"); box.parentNode.insertBefore(bar, box);
  });

  /* ---------- greeting + date ---------- */
  var greet = $("[data-adm-greet]"), dateEl = $("[data-adm-date]");
  var fill = function () {
    var h = new Date().getHours();
    var g = h < 5 ? ["শুভ রাত্রি", "Good night"] : h < 12 ? ["সুপ্রভাত", "Good morning"] : h < 17 ? ["শুভ অপরাহ্ন", "Good afternoon"] : h < 20 ? ["শুভ সন্ধ্যা", "Good evening"] : ["শুভ রাত্রি", "Good evening"];
    if (greet) greet.innerHTML = '<span class="lang-bn">' + g[0] + '</span><span class="lang-en">' + g[1] + '</span>';
    if (dateEl) {
      var d = new Date(), o = { weekday: "long", day: "numeric", month: "long", year: "numeric" };
      dateEl.textContent = d.toLocaleDateString(lang() === "bn" ? "bn-BD" : "en-GB", o);
    }
  };
  fill(); document.addEventListener("cb:lang", fill);
})();
