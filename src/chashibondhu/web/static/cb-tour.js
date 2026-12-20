/* ChashiBondhu guided tour v2. Needs cb-tour-data.js (steps) and cb-tour.css. No other library.
   - A highlighted "Take a tour" button stays on the screen on every page (like the "Ask the assistant" button).
   - New visitor (not logged in): one easy welcome tour, no questions asked. Logged-in farmer / customer: a tour for their role.
   - Someone who has seen a tour before: the button gives a short tour of THE PAGE they are on, not the beginning again.
   - Made for people who read little: one short sentence, big buttons, "Listen" reads it aloud slowly in Bangla, step dots.
   - Progress is kept in localStorage so the tour carries on after a page change. Close it any time with the X or Esc. */
(function () {
  "use strict";
  var TOURS = window.CB_TOURS || {}, PAGES = window.CB_PAGES || [];
  var ROLE = window.CB_ROLE || "guest";
  var K_STATE = "cb_tour", K_DONE = "cb_tour_done", K_SEEN = "cb_tour_seen", K_PROMPT = "cb_tour_prompt_", K_AUTO = "cb_tour_auto", MAX_AGE = 15 * 60 * 1000;
  var root, el = {}, tourId = null, idx = 0, navFor = -1, target = null, opener = null, rafId = 0, fab = null, cur = null;
  var reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var ME = ROLE === "farmer" || ROLE === "customer" ? ROLE : "guest";          /* which full tour belongs to this person */

  /* ---------- small helpers */
  function store(k, v) { try { if (v === undefined) return localStorage.getItem(k); if (v === null) localStorage.removeItem(k); else localStorage.setItem(k, v); } catch (e) { /* private mode */ } return null; }
  function lang() { try { if (window.cbLang) return window.cbLang() === "en" ? "en" : "bn"; } catch (e) { /* fall through */ } return document.documentElement.getAttribute("data-lang") === "en" ? "en" : "bn"; }
  function tx(o) { return o ? (o[lang()] || o.bn || o.en || "") : ""; }
  function say(bn, en) { return lang() === "bn" ? bn : en; }
  function digits(n) { return lang() === "bn" ? String(n).replace(/\d/g, function (d) { return "০১২৩৪৫৬৭৮৯"[d]; }) : String(n); }
  function here() { return location.pathname + location.search; }
  function save() { store(K_STATE, JSON.stringify({ id: tourId, i: idx, nav: navFor, t: Date.now() })); }
  function loadState() { try { var s = JSON.parse(store(K_STATE)); if (s && s.id && TOURS[s.id] && Date.now() - s.t < MAX_AGE) return s; } catch (e) { /* ignore */ } return null; }
  function visible(n) { if (!n) return false; var r = n.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(n).visibility !== "hidden"; }
  function findTarget(step) {
    var list = [].concat(step.target || []);
    for (var j = 0; j < list.length; j++) {
      try {
        if (typeof list[j] === "function") { var f = list[j](); if (visible(f)) return f; continue; }
        var all = document.querySelectorAll(list[j]);
        for (var k = 0; k < all.length; k++) if (visible(all[k])) return all[k];
      } catch (e) { /* a selector this browser cannot read: try the next one */ }
    }
    return null;
  }
  function closePhoneMenu() { var d = document.getElementById("cbDrawer"); if (d && d.classList.contains("open")) { var b = document.querySelector("[data-cb-burger]"); if (b) b.click(); } }
  function pageTourId() {
    for (var i = 0; i < PAGES.length; i++) {
      if (new RegExp(PAGES[i][0]).test(here()) || new RegExp(PAGES[i][0]).test(location.pathname)) { var id = typeof PAGES[i][1] === "function" ? PAGES[i][1]() : PAGES[i][1]; if (TOURS[id]) return id; }
    }
    return null;
  }

  /* ---------- read aloud: slowly, sentence by sentence */
  var synth = window.speechSynthesis, voices = [];
  function loadVoices() { try { voices = synth ? synth.getVoices() : []; } catch (e) { voices = []; } }
  if (synth) { loadVoices(); if (synth.addEventListener) synth.addEventListener("voiceschanged", loadVoices); }
  function voiceFor(l) { for (var i = 0; i < voices.length; i++) if (String(voices[i].lang).toLowerCase().replace("_", "-").indexOf(l) === 0) return voices[i]; return null; }
  function canSpeak() { return !!(synth && window.SpeechSynthesisUtterance); }
  function noVoice() { return lang() === "bn" && voices.length > 0 && !voiceFor("bn"); }
  function stopSpeech() { try { if (synth) synth.cancel(); } catch (e) { /* ignore */ } if (el.listen) el.listen.classList.remove("is-on"); }
  function pieces(t) { return (String(t).replace(/\s+/g, " ").match(/[^।.!?]+[।.!?]?/g) || [t]).map(function (s) { return s.trim(); }).filter(Boolean); }
  function speak(title, text) {
    if (!canSpeak()) return;
    stopSpeech();
    if (el.hint) el.hint.hidden = !noVoice();
    if (noVoice()) return;
    var l = lang(), v = voiceFor(l === "bn" ? "bn" : "en"), parts = [title].concat(pieces(text));
    if (el.listen) el.listen.classList.add("is-on");
    parts.forEach(function (p, i) {
      var u = new SpeechSynthesisUtterance(p);
      u.lang = l === "bn" ? "bn-BD" : "en-US"; if (v) u.voice = v;
      u.rate = l === "bn" ? 0.75 : 0.85;                         /* slow on purpose */
      if (i === parts.length - 1) u.onend = u.onerror = function () { if (el.listen) el.listen.classList.remove("is-on"); };
      synth.speak(u);
    });
  }
  function speakCurrent() { if (el.title) speak(el.title.textContent, el.text.textContent); }

  /* ---------- the card */
  function build() {
    if (root) return;
    root = document.createElement("div");
    root.className = "tr-root";
    root.setAttribute("role", "dialog"); root.setAttribute("aria-modal", "true"); root.setAttribute("aria-labelledby", "trTitle");
    root.innerHTML =
      '<div class="tr-block"></div><div class="tr-spot" hidden></div>' +
      '<div class="tr-card" tabindex="-1">' +
        '<button class="tr-x" type="button"><i class="fa-solid fa-xmark" aria-hidden="true"></i></button>' +
        '<div class="tr-head"><span class="tr-ico"><i class="fa-solid" aria-hidden="true"></i></span><span class="tr-count"></span></div>' +
        '<h2 class="tr-title" id="trTitle"></h2><p class="tr-text" id="trText"></p>' +
        '<p class="tr-hint" hidden></p>' +
        '<div class="tr-ctas"></div>' +
        '<div class="tr-dots" aria-hidden="true"></div>' +
        '<div class="tr-actions">' +
          '<button class="tr-next" type="button"><span></span><b aria-hidden="true">&rarr;</b></button>' +
          '<button class="tr-back" type="button"><i class="fa-solid fa-arrow-left" aria-hidden="true"></i><span></span></button>' +
          '<button class="tr-listen" type="button"><i class="fa-solid fa-volume-high" aria-hidden="true"></i><span></span></button>' +
        '</div>' +
        '<button class="tr-auto" type="button" aria-pressed="false"><span class="tr-switch" aria-hidden="true"></span><span class="tr-auto-t"></span></button>' +
      '</div>';
    document.body.appendChild(root);
    el = { block: root.querySelector(".tr-block"), spot: root.querySelector(".tr-spot"), card: root.querySelector(".tr-card"), x: root.querySelector(".tr-x"),
      ico: root.querySelector(".tr-ico i"), count: root.querySelector(".tr-count"), title: root.querySelector(".tr-title"), text: root.querySelector(".tr-text"),
      hint: root.querySelector(".tr-hint"), ctas: root.querySelector(".tr-ctas"), dots: root.querySelector(".tr-dots"), listen: root.querySelector(".tr-listen"),
      back: root.querySelector(".tr-back"), next: root.querySelector(".tr-next"), auto: root.querySelector(".tr-auto") };
    el.x.addEventListener("click", function () { close(); });
    el.next.addEventListener("click", function () { go(1); });
    el.back.addEventListener("click", function () { go(-1); });
    el.listen.addEventListener("click", function () { if (el.listen.classList.contains("is-on")) stopSpeech(); else speakCurrent(); });
    el.auto.addEventListener("click", function () { var on = store(K_AUTO) !== "1"; store(K_AUTO, on ? "1" : "0"); paintAuto(); if (on) speakCurrent(); else stopSpeech(); });
    el.ctas.addEventListener("click", function (e) {
      var b = e.target.closest("[data-tour],[data-full]"); if (!b) return;
      if (b.hasAttribute("data-full")) begin(ME); else begin(b.getAttribute("data-tour"));
    });
    document.addEventListener("keydown", onKey, true);
    window.addEventListener("resize", queuePlace); window.addEventListener("scroll", queuePlace, true);
  }
  function onKey(e) {
    if (!root) return;
    if (e.key === "Escape") { e.preventDefault(); close(); return; }
    if (e.key === "ArrowRight") { go(1); return; }
    if (e.key === "ArrowLeft") { go(-1); return; }
    if (e.key === "Tab") {                                     /* keep keyboard focus inside the card */
      var f = [].filter.call(el.card.querySelectorAll("button, a[href]"), function (n) { return !n.hidden && n.offsetParent !== null; });
      if (!f.length) return;
      var first = f[0], last = f[f.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
      else if (!el.card.contains(document.activeElement)) { e.preventDefault(); first.focus(); }
    }
  }
  function paintAuto() {
    var on = store(K_AUTO) === "1";
    el.auto.setAttribute("aria-pressed", String(on));
    el.auto.querySelector(".tr-auto-t").textContent = say("প্রতিটি ধাপ নিজে নিজে পড়ে শোনাও", "Read every step aloud");
    el.auto.hidden = !canSpeak();
  }
  function addCta(opts) {
    var n = document.createElement(opts.href ? "a" : "button"); n.className = "tr-cta" + (opts.primary ? " primary" : "");
    if (opts.href) n.setAttribute("href", opts.href); else n.type = "button";
    if (opts.tour) n.setAttribute("data-tour", opts.tour);
    if (opts.full) n.setAttribute("data-full", "1");
    n.textContent = opts.label; el.ctas.appendChild(n);
  }

  /* ---------- paint one step (also used again when the language is switched) */
  function paint(step, centered) {
    cur = { step: step, centered: centered };
    var tour = TOURS[tourId], n = tour.steps.length, last = idx === n - 1;
    el.ico.className = "fa-solid " + (step.icon || "fa-circle-question");
    el.count.textContent = say("ধাপ ", "Step ") + digits(idx + 1) + " / " + digits(n);
    el.title.textContent = tx(step.title); el.text.textContent = tx(step.text);
    el.x.setAttribute("aria-label", say("বন্ধ করুন", "Close the tour"));
    el.back.hidden = idx === 0; el.back.querySelector("span").textContent = say("পিছনে", "Back");
    el.next.querySelector("span").textContent = last ? say("শেষ", "Finish") : say("পরের ধাপ", "Next");
    el.next.classList.toggle("is-finish", last);
    el.listen.querySelector("span").textContent = say("শুনুন", "Listen"); el.listen.hidden = !canSpeak();
    el.listen.setAttribute("aria-label", say("এই ধাপ ধীরে ধীরে পড়ে শোনান", "Read this step aloud, slowly"));
    el.hint.hidden = true; el.hint.textContent = say("এই ফোনে বাংলা কণ্ঠ পাওয়া যায়নি। ফোনের সেটিংস → ভাষা → টেক্সট-টু-স্পিচ থেকে বাংলা চালু করুন।", "No Bangla voice found on this device. Turn on Bangla in Settings → Language → Text-to-speech.");
    el.ctas.innerHTML = "";
    [].concat(step.cta || []).forEach(function (c, i, all) { addCta({ href: c.href, tour: c.tour, label: tx({ bn: c.bn, en: c.en }), primary: all.length > 1 || !!c.tour }); });
    if (last && tour.context) addCta({ full: true, label: say("শুরু থেকে পুরো ঘুরে দেখুন", "Show me the whole tour") });
    el.dots.hidden = n > 14; el.dots.innerHTML = "";
    for (var i = 0; i < n; i++) { var d = document.createElement("span"); if (i === idx) d.className = "on"; else if (i < idx) d.className = "done"; el.dots.appendChild(d); }
    paintAuto();
  }

  /* ---------- placing the spotlight and the card */
  function queuePlace() { if (!rafId && root) rafId = requestAnimationFrame(place); }
  function place() {
    rafId = 0; if (!root) return;
    var vw = window.innerWidth, vh = window.innerHeight, card = el.card, pad = 8;
    if (!target || !document.contains(target)) {
      el.spot.hidden = true; el.block.classList.add("dim"); card.className = "tr-card tr-center"; card.style.top = card.style.left = ""; return;
    }
    el.block.classList.remove("dim"); el.spot.hidden = false;
    var r = target.getBoundingClientRect();
    el.spot.style.top = (r.top - pad) + "px"; el.spot.style.left = (r.left - pad) + "px";
    el.spot.style.width = (r.width + pad * 2) + "px"; el.spot.style.height = (r.height + pad * 2) + "px";
    if (vw < 640) { card.className = "tr-card tr-dock"; card.style.top = card.style.left = ""; return; }      /* phones: the card sits at the bottom */
    card.className = "tr-card"; card.style.top = card.style.left = "0px";
    var cw = card.offsetWidth, ch = card.offsetHeight, gap = 16, top, left = Math.min(Math.max(12, r.left), vw - cw - 12), tall = r.height > vh * 0.55;
    if (!tall && r.bottom + gap + ch <= vh - 12) top = r.bottom + gap;
    else if (!tall && r.top - gap - ch >= 12) top = r.top - gap - ch;
    else if (r.right + gap + cw <= vw - 12) { left = r.right + gap; top = Math.min(Math.max(12, r.top), vh - ch - 12); }
    else if (r.left - gap - cw >= 12) { left = r.left - gap - cw; top = Math.min(Math.max(12, r.top), vh - ch - 12); }
    else { top = vh - ch - 12; left = vw - cw - 12; }
    card.style.top = top + "px"; card.style.left = left + "px";
  }
  function reveal() {                                            /* bring the pointed-at thing into view (above the card on phones) */
    if (!target) return;
    var r = target.getBoundingClientRect(), vh = window.innerHeight, phone = window.innerWidth < 640;
    var top = 76, bottom = vh - (phone ? el.card.offsetHeight + 16 : 12);
    if (r.top >= top && r.bottom <= bottom) return;
    var want = r.height > bottom - top ? r.top - top : r.top + r.height / 2 - (top + bottom) / 2;
    window.scrollBy({ top: want, left: 0, behavior: reduced ? "auto" : "smooth" });
  }

  /* ---------- moving through the steps */
  function show(i) {
    var tour = TOURS[tourId]; if (!tour) return close();
    idx = Math.max(0, Math.min(i, tour.steps.length - 1));
    var step = tour.steps[idx], onPage = !step.path || new RegExp(step.path).test(here());
    if (!onPage && navFor !== idx) {                               /* this step lives on another page: go there, the tour resumes by itself */
      navFor = idx; save();
      var u = typeof step.goto === "function" ? step.goto() : step.goto;
      Promise.resolve(u).then(function (url) { if (url) location.href = url; else render(step, true); }, function () { render(step, true); });
      return;
    }
    render(step, !onPage);                                          /* landed somewhere else (a redirect): still show the words, in the middle */
  }
  function render(step, centered) {
    build(); closePhoneMenu(); save();
    target = centered ? null : findTarget(step);
    paint(step, centered);
    document.body.classList.add("tr-open");
    if (target) { try { target.scrollIntoView({ block: "center", behavior: "auto" }); } catch (e) { /* ignore */ } }
    place(); reveal(); setTimeout(function () { place(); reveal(); setTimeout(place, 350); }, 60);
    try { el.next.focus({ preventScroll: true }); } catch (e) { /* ignore */ }
    if (store(K_AUTO) === "1") speak(el.title.textContent, el.text.textContent);
  }
  function go(d) {
    stopSpeech();
    var tour = TOURS[tourId]; if (!tour) return;
    if (d > 0 && idx >= tour.steps.length - 1) return finish();
    show(idx + d);
  }
  function begin(id, opts) {
    if (!TOURS[id]) return;
    if (opts && opts.auto !== undefined) store(K_AUTO, opts.auto ? "1" : "0");
    store(K_SEEN, "1"); paintFab(); tourId = id; navFor = -1; stopSpeech(); show(0);
  }
  function finish() { store(K_DONE + "_" + tourId, "1"); close(true); }
  function close(done) {
    stopSpeech(); store(K_STATE, null);
    if (root) { document.removeEventListener("keydown", onKey, true); window.removeEventListener("resize", queuePlace); window.removeEventListener("scroll", queuePlace, true); root.remove(); root = null; el = {}; }
    document.body.classList.remove("tr-open"); target = null; tourId = null; cur = null;
    if (opener && document.contains(opener) && !done) { try { opener.focus({ preventScroll: true }); } catch (e) { /* ignore */ } }
  }

  /* ---------- starting: the smart button */
  function start() {
    if (ROLE === "admin") return;
    closePhoneMenu();
    var seen = store(K_SEEN) === "1", pageTour = seen ? pageTourId() : null;
    begin(pageTour || ME);                      /* new: the whole tour for this person. Seen before: this page only (or the whole tour if the page has none) */
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest("[data-cb-tour-start]"); if (!b) return;
    e.preventDefault(); opener = b;
    var id = b.getAttribute("data-cb-tour"); if (id && TOURS[id]) begin(id); else start();
  });

  /* ---------- the highlighted button that stays on the screen (like "Ask the assistant") ----------
     It is written into the page by base.html, so it exists even if this script is late or an old copy is cached.
     This code only brings it to life, puts it back if anything removes it, and keeps it out of the way of other buttons. */
  function makeFab() {
    if (ROLE === "admin") return;
    fab = document.querySelector(".tr-fab");
    if (!fab) {                                                     /* page without the built-in button: create it */
      fab = document.createElement("button"); fab.type = "button"; fab.className = "tr-fab"; fab.setAttribute("data-cb-tour-start", "");
      fab.innerHTML = '<span class="tr-fab-ic"><i class="fa-solid fa-route" aria-hidden="true"></i></span><span class="tr-fab-txt"></span>';
      fab.querySelector(".tr-fab-txt").setAttribute("data-made", "1");
      document.body.appendChild(fab);
    }
    paintFab(); keepFab();
  }
  function paintFab() {
    if (!fab) return;
    var t = fab.querySelector(".tr-fab-txt[data-made]"); if (t) t.textContent = say("ঘুরে দেখুন", "Take a tour");
    fab.setAttribute("aria-label", say("সাইট ঘুরে দেখুন। ধাপে ধাপে দেখানো হবে।", "Take a tour of the site, step by step"));
    fab.classList.toggle("is-new", store(K_SEEN) !== "1");           /* never used a tour: it bounces to be noticed */
    var ast = document.querySelector(".cb-fab");                     /* stack above the assistant button only where there is one */
    fab.classList.toggle("is-low", !(ast && visible(ast)));
  }
  var kept = false;
  function keepFab() {                                               /* "always there": put it back if anything removes or hides it */
    if (kept) return; kept = true;
    function ensure() {
      if (ROLE === "admin") return;
      if (!fab || !document.body.contains(fab)) { fab = null; makeFab(); return; }
      if (fab.hidden) fab.hidden = false;
      paintFab();
    }
    new MutationObserver(function () { if (fab && !document.body.contains(fab)) ensure(); }).observe(document.body, { childList: true });
    window.addEventListener("pageshow", ensure); document.addEventListener("visibilitychange", ensure); window.addEventListener("resize", paintFab);
    setInterval(ensure, 3000);
    /* small while the page is scrolling down or a field is being typed in, full again when it rests: still on the screen, never gone */
    var lastY = window.scrollY, idle = 0;
    window.addEventListener("scroll", function () {
      var y = window.scrollY; if (!fab) return;
      if (y > lastY + 6 && y > 120) fab.classList.add("is-mini"); else if (y < lastY - 6 || y < 80) fab.classList.remove("is-mini");
      lastY = y; clearTimeout(idle); idle = setTimeout(function () { if (fab) fab.classList.remove("is-mini"); }, 2200);
    }, { passive: true });
    document.addEventListener("focusin", function (e) { if (fab && /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) fab.classList.add("is-mini"); });
    document.addEventListener("focusout", function () { setTimeout(function () { if (fab && !/^(INPUT|TEXTAREA|SELECT)$/.test((document.activeElement || {}).tagName || "")) fab.classList.remove("is-mini"); }, 400); });
    new MutationObserver(paintFab).observe(document.documentElement, { attributes: true, attributeFilter: ["data-lang"] });
  }

  /* ---------- a gentle one-time invitation: first visit (not logged in), or the first time a farmer / customer is logged in */
  function invite() {
    if (ROLE === "admin" || store(K_PROMPT + ME) || store(K_SEEN) === "1" || loadState() || root) return;
    var p = location.pathname; if (/^\/(login|register|checkout|cart)/.test(p) || p === "/assistant") return;
    var box = document.createElement("div"); box.className = "tr-invite"; box.setAttribute("role", "region");
    box.innerHTML = '<div class="tr-invite-top"><span class="tr-ico"><i class="fa-solid fa-route" aria-hidden="true"></i></span><div><b></b><p></p></div></div>' +
      '<div class="tr-invite-acts"><button type="button" class="tr-yes"><i class="fa-solid fa-volume-high" aria-hidden="true"></i><span></span></button>' +
      '<button type="button" class="tr-read"><i class="fa-solid fa-book-open" aria-hidden="true"></i><span></span></button><button type="button" class="tr-no"></button></div>';
    function words() {
      box.setAttribute("aria-label", say("সাইট ঘুরে দেখুন", "Take a tour"));
      box.querySelector("b").textContent = ME === "guest" ? say("স্বাগতম! সাইটটি ঘুরে দেখবেন?", "Welcome! Take a quick tour?") : say("আপনার পাতা ঘুরে দেখবেন?", "Take a tour of your page?");
      box.querySelector("p").textContent = say("ধাপে ধাপে, ধীরে ধীরে দেখানো হবে।", "We will show you step by step, slowly.");
      box.querySelector(".tr-yes span").textContent = say("শুনে শুনে দেখুন", "Listen and watch"); box.querySelector(".tr-read span").textContent = say("পড়ে দেখুন", "Read and watch");
      box.querySelector(".tr-no").textContent = say("পরে", "Later");
      box.querySelector(".tr-yes").hidden = !canSpeak();
    }
    words();
    function go(auto) { store(K_PROMPT + ME, "1"); box.remove(); opener = null; begin(ME, { auto: auto }); }
    box.querySelector(".tr-yes").addEventListener("click", function () { go(true); });
    box.querySelector(".tr-read").addEventListener("click", function () { go(false); });
    box.querySelector(".tr-no").addEventListener("click", function () { store(K_PROMPT + ME, "1"); box.remove(); });
    setTimeout(function () { if (!root && !store(K_PROMPT + ME) && store(K_SEEN) !== "1") document.body.appendChild(box); }, 2200);
    new MutationObserver(words).observe(document.documentElement, { attributes: true, attributeFilter: ["data-lang"] });
  }

  /* ---------- carry on after a page change; follow the language switch */
  function boot() {
    makeFab();
    var s = loadState(), resume = false;
    if (s && ROLE !== "admin") {
      var st = TOURS[s.id].steps[s.i], here0 = !st || !st.path || new RegExp(st.path).test(here());
      resume = here0 || s.nav === s.i;                     /* the tour sent us here (or this page is its page). Otherwise it is old: forget it */
      if (!resume) store(K_STATE, null);
    }
    if (resume) { tourId = s.id; navFor = s.nav; build(); show(s.i); } else invite();
    new MutationObserver(function () { if (root && cur && cur.step) paint(cur.step, cur.centered); }).observe(document.documentElement, { attributes: true, attributeFilter: ["data-lang"] });
  }
  window.cbTour = { start: start, begin: begin, close: close };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot); else boot();
})();
