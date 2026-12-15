/* ChashiBondhu news.
   List page   : kind filter (All / Video / Article) + pages (9 per page, numbered, remembers the page in the address so Back works).
   Article page: play the video on this site (tap to load), text size A-/A+ (remembered), Listen (reads the article aloud). */
(function () {
  "use strict";
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var lang = function () { return window.cbLang ? window.cbLang() : "bn"; };
  var num = function (n) { return window.cbNum ? window.cbNum(n) : String(n); };
  var L = function (b, e) { return lang() === "bn" ? b : e; };

  /* ================================================= list page ================================================= */
  var box = $("[data-news]");
  if (box) {
    var PER = 9;
    var cards = $$(".cb-ncard", box), chips = $$(".cb-newschips button", box);
    var pager = $("[data-pager]", box), info = $("[data-pinfo]", box), grid = $(".cb-newsgrid", box);
    var kind = "all", page = 1, first = true;

    var readHash = function () {
      var m = String(location.hash).replace(/^#/, ""), o = {};
      m.split("&").forEach(function (p) { var kv = p.split("="); if (kv[0]) o[kv[0]] = decodeURIComponent(kv[1] || ""); });
      return o;
    };
    var writeHash = function (push) {
      var h = (kind !== "all" ? "kind=" + encodeURIComponent(kind) : "") + (page > 1 ? (kind !== "all" ? "&" : "") + "page=" + page : "");
      var url = location.pathname + location.search + (h ? "#" + h : "");
      try { push ? history.pushState(null, "", url) : history.replaceState(null, "", url); } catch (e) { /* ignore */ }
    };

    var pageButtons = function (cur, total) {
      var set = {}, out = [];
      [1, 2, cur - 1, cur, cur + 1, total - 1, total].forEach(function (n) { if (n >= 1 && n <= total) set[n] = 1; });
      var list = Object.keys(set).map(Number).sort(function (a, b) { return a - b; });
      list.forEach(function (n, i) { if (i && n - list[i - 1] > 1) out.push("gap"); out.push(n); });
      return out;
    };

    var render = function (push, scroll) {
      var vis = cards.filter(function (c) { return kind === "all" || c.getAttribute("data-kind") === kind; });
      var total = Math.max(1, Math.ceil(vis.length / PER));
      page = Math.min(Math.max(1, page), total);
      var from = (page - 1) * PER, to = Math.min(vis.length, from + PER);
      cards.forEach(function (c) { c.hidden = true; });
      vis.slice(from, to).forEach(function (c) { c.hidden = false; });
      chips.forEach(function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-kind") === kind)); });

      info.textContent = vis.length
        ? L(num(vis.length) + "টির মধ্যে " + num(from + 1) + "–" + num(to) + "টি দেখানো হচ্ছে", "Showing " + (from + 1) + "–" + to + " of " + vis.length)
        : "";
      pager.innerHTML = "";
      pager.hidden = total < 2;
      if (total > 1) {
        var mk = function (label, p, cls, dis, aria) {
          var b = document.createElement("button"); b.type = "button"; b.innerHTML = label; if (cls) b.className = cls; b.disabled = !!dis;
          if (aria) b.setAttribute("aria-label", aria);
          b.addEventListener("click", function () { page = p; writeHash(true); render(false, true); });
          return b;
        };
        pager.appendChild(mk("‹ <span>" + L("আগের", "Previous") + "</span>", page - 1, "nav", page === 1, L("আগের পাতা", "Previous page")));
        pageButtons(page, total).forEach(function (n) {
          if (n === "gap") { var g = document.createElement("span"); g.className = "gap"; g.textContent = "…"; pager.appendChild(g); return; }
          var b = mk(num(n), n, "", false, L("পাতা ", "Page ") + n);
          if (n === page) b.setAttribute("aria-current", "page");
          pager.appendChild(b);
        });
        pager.appendChild(mk("<span>" + L("পরের", "Next") + "</span> ›", page + 1, "nav", page === total, L("পরের পাতা", "Next page")));
      }
      if (scroll && grid) { var y = grid.getBoundingClientRect().top + window.pageYOffset - 150; window.scrollTo({ top: Math.max(0, y), behavior: "smooth" }); }
    };

    chips.forEach(function (b) {
      b.addEventListener("click", function () { kind = b.getAttribute("data-kind"); page = 1; writeHash(true); render(); });
    });
    var fromHash = function () {
      var h = readHash(); kind = h.kind || "all"; page = parseInt(h.page, 10) || 1;
      if (!chips.some(function (b) { return b.getAttribute("data-kind") === kind; })) kind = "all";
      render();
    };
    window.addEventListener("popstate", fromHash); window.addEventListener("hashchange", fromHash);
    document.addEventListener("cb:lang", function () { render(); });
    fromHash();
  }

  /* ============================================== article page ============================================== */
  var read = $("[data-read]");
  if (!read) return;
  var title = (($("[data-read-title]") || {}).textContent || document.title).trim();

  /* ---- text size (remembered) ---- */
  var KEY = "cb_read_size", size = 0;
  try { size = parseInt(localStorage.getItem(KEY), 10) || 0; } catch (e) { size = 0; }
  var sizeBtns = $$("button[data-size]", read);
  var setSize = function (n) {
    size = Math.max(-1, Math.min(2, n)); read.setAttribute("data-size", String(size));
    try { localStorage.setItem(KEY, String(size)); } catch (e) { /* ignore */ }
    sizeBtns.forEach(function (b) { b.disabled = (parseInt(b.getAttribute("data-size"), 10) < 0 && size <= -1) || (parseInt(b.getAttribute("data-size"), 10) > 0 && size >= 2); });
  };
  sizeBtns.forEach(function (b) { b.addEventListener("click", function () { setSize(size + parseInt(b.getAttribute("data-size"), 10)); }); });
  setSize(size);

  /* ---- video on this site (nothing downloads until the farmer taps) ---- */
  var ytId = function (u) {
    var m = String(u || "").match(/(?:youtu\.be\/|youtube\.com\/(?:watch\?(?:.*&)?v=|embed\/|shorts\/|live\/))([\w-]{11})/);
    return m ? m[1] : null;
  };
  var vid = $("[data-video]", read);
  if (vid) {
    var url = vid.getAttribute("data-video"), id = ytId(url);
    if (id) {
      var fallbackLink = $("a", vid);
      var btn = document.createElement("button"); btn.type = "button";
      btn.setAttribute("aria-label", L("ভিডিও চালান", "Play video"));
      btn.style.backgroundImage = "url(https://i.ytimg.com/vi/" + id + "/hqdefault.jpg)";
      btn.innerHTML = '<span><i class="fa-solid fa-circle-play" aria-hidden="true"></i>' + L("ভিডিও চালান", "Play video") + "</span>";
      btn.addEventListener("click", function () {
        var f = document.createElement("iframe");
        f.src = "https://www.youtube-nocookie.com/embed/" + id + "?autoplay=1&rel=0&playsinline=1";
        f.title = title; f.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen"; f.allowFullscreen = true;
        f.referrerPolicy = "strict-origin-when-cross-origin";
        vid.innerHTML = ""; vid.appendChild(f);
      });
      vid.innerHTML = ""; vid.appendChild(btn); vid.classList.add("is-player");
      var more = document.createElement("p"); more.className = "cb-vidlink";
      more.innerHTML = '<a target="_blank" rel="noopener noreferrer nofollow" href="' + url.replace(/"/g, "&quot;") + '">' + L("ভিডিও চলছে না? YouTube-এ দেখুন", "Not playing? Watch on YouTube") + "</a>";
      vid.parentNode.insertBefore(more, vid.nextSibling);
      void fallbackLink;
    }
  }

  /* ---- Listen (reads the article aloud) ---- */
  var synth = window.speechSynthesis, listen = $("[data-listen]", read), ltxt = $("[data-listen-txt]", read), note = $("[data-listen-note]", read);
  if (!(synth && listen && window.SpeechSynthesisUtterance)) return;     /* browser cannot speak: the button stays hidden */
  listen.hidden = false;

  var isBn = function (s) { var b = (s.match(/[ঀ-৿]/g) || []).length, e = (s.match(/[A-Za-z]/g) || []).length; return b >= e; };
  var voices = function () { try { return synth.getVoices() || []; } catch (e) { return []; } };
  var pick = function (code) {
    var vs = voices().filter(function (v) { return String(v.lang || "").toLowerCase().replace("_", "-").indexOf(code) === 0; });
    return vs.filter(function (v) { return v.localService; })[0] || vs[0] || null;
  };
  var whenVoices = function (cb) {                                      /* Chrome fills the voice list a moment after load */
    if (voices().length) return cb();
    var done = false, go = function () { if (!done) { done = true; cb(); } };
    try { synth.addEventListener("voiceschanged", go, { once: true }); } catch (e) { /* old browser */ }
    setTimeout(go, 1200);
  };
  var chunks = function (text) {                                         /* short pieces: long ones get cut off by Chrome */
    var parts = text.replace(/\s+/g, " ").trim().match(/[^।.!?;]+[।.!?;]?/g) || [text], out = [], cur = "";
    parts.forEach(function (p) {
      if ((cur + p).length > 170 && cur) { out.push(cur.trim()); cur = p; } else cur += p;
    });
    if (cur.trim()) out.push(cur.trim());
    return out.length ? out : [text];
  };

  var on = false, queue = [], qi = 0, current = null, runId = 0;
  var setUi = function () {
    listen.classList.toggle("is-on", on);
    ltxt.textContent = on ? L("থামান", "Stop") : L("শুনুন", "Listen");
    $("i", listen).className = "fa-solid " + (on ? "fa-stop" : "fa-volume-high");
  };
  var say = function (msg) { if (msg) { note.textContent = msg; note.hidden = false; } else { note.hidden = true; } };
  var mark = function (el) {
    if (current) current.classList.remove("is-speaking");
    current = el || null; if (current) { current.classList.add("is-speaking"); try { current.scrollIntoView({ block: "center", behavior: "smooth" }); } catch (e) { /* ignore */ } }
  };
  var stop = function () { runId++; on = false; try { synth.cancel(); } catch (e) { /* ignore */ } mark(null); setUi(); };

  var build = function () {
    var segs = [], h = $("[data-read-title]", read), s = $("[data-read-sum]", read);
    if (h) segs.push({ el: h, text: h.textContent });
    if (s) segs.push({ el: s, text: s.textContent });
    $$("[data-read-body] p", read).forEach(function (p) { segs.push({ el: p, text: p.textContent }); });
    var q = [];
    segs.forEach(function (sg) { chunks(sg.text).forEach(function (c, i, arr) { q.push({ el: sg.el, text: c, last: i === arr.length - 1 }); }); });
    return q;
  };

  var next = function (id) {
    if (id !== runId || !on) return;
    if (qi >= queue.length) { stop(); return; }
    var item = queue[qi++], bn = isBn(item.text), v = pick(bn ? "bn" : "en");
    if (bn && !v) {
      stop();
      say(L("এই ডিভাইসে বাংলা ভয়েস পাওয়া যায়নি। মোবাইলে: Settings → Text-to-speech → Google Text-to-speech → ভয়েস ডেটা ইনস্টল করুন → বাংলা। কম্পিউটারে: Windows Settings → Time & language → Speech থেকে বাংলা ভয়েস যোগ করুন (বা Microsoft Edge ব্যবহার করুন)।",
            "No Bangla voice was found on this device. On a phone: Settings → Text-to-speech → Google Text-to-speech → Install voice data → Bangla. On a computer: add a Bangla voice in Windows Settings → Time & language → Speech, or use Microsoft Edge."));
      return;
    }
    if (item.el !== current) mark(item.el);
    var u = new SpeechSynthesisUtterance(item.text);
    u.lang = v ? v.lang : (bn ? "bn-BD" : "en-US"); if (v) u.voice = v;
    u.rate = 0.92;
    u.onend = function () { next(id); };
    u.onerror = function (e) {
      if (id !== runId) return;
      var code = e && e.error;
      if (code === "canceled" || code === "interrupted") return;
      stop();
      say(L("পড়ে শোনানো যায়নি (" + (code || "error") + ")। অন্য ব্রাউজারে বা মোবাইলে চেষ্টা করুন।", "Could not read it aloud (" + (code || "error") + "). Try another browser or a phone."));
    };
    try { synth.speak(u); } catch (e) { stop(); }
  };

  listen.addEventListener("click", function () {
    if (on) { stop(); return; }
    say("");
    on = true; setUi();
    var id = ++runId;
    try { synth.cancel(); } catch (e) { /* ignore */ }
    queue = build(); qi = 0;
    whenVoices(function () { next(id); });
  });
  window.addEventListener("pagehide", function () { try { synth.cancel(); } catch (e) { /* ignore */ } });
  document.addEventListener("cb:lang", function () { setUi(); });
})();
