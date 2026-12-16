/* ChashiBondhu guided tour. Needs cb-tour-data.js (steps) and cb-tour.css. No other library.
   - Press any element with  data-cb-tour-start  (optional data-cb-tour="guest|join_farmer|join_customer|farmer|customer").
   - The tour points at the real buttons of the real pages, one step at a time, and goes to the next page by itself.
   - Made for people who read little: big buttons, one short sentence, "Listen" reads the step aloud, progress dots.
   - Progress is kept in localStorage, so the tour carries on after a page change. Close it any time with the X or Esc. */
(function () {
  "use strict";
  var TOURS = window.CB_TOURS || {}, CHOICES = window.CB_TOUR_CHOICES || [];
  var ROLE = window.CB_ROLE || "guest";
  var K_STATE = "cb_tour", K_DONE = "cb_tour_done", K_PROMPT = "cb_tour_prompt", K_AUTO = "cb_tour_auto", MAX_AGE = 60 * 60 * 1000;
  var root, el = {}, tourId = null, idx = 0, navFor = -1, target = null, opener = null, rafId = 0, chooser = false;
  var reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------- small helpers */
  function store(k, v) { try { if (v === undefined) return localStorage.getItem(k); if (v === null) localStorage.removeItem(k); else localStorage.setItem(k, v); } catch (e) { /* private mode */ } return null; }
  function lang() { try { if (window.cbLang) return window.cbLang() === "en" ? "en" : "bn"; } catch (e) { /* fall through */ } return document.documentElement.getAttribute("data-lang") === "en" ? "en" : "bn"; }
  function tx(o) { return o ? (o[lang()] || o.bn || o.en || "") : ""; }
  function digits(n) { return lang() === "bn" ? String(n).replace(/\d/g, function (d) { return "০১২৩৪৫৬৭৮৯"[d]; }) : String(n); }
  function here() { return location.pathname + location.search; }
  function say(bn, en) { return lang() === "bn" ? bn : en; }
  function save(extra) { var s = { id: tourId, i: idx, nav: navFor, t: Date.now() }; store(K_STATE, JSON.stringify(s)); return extra; }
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

  /* ---------- read aloud */
  var synth = window.speechSynthesis, voices = [];
  function loadVoices() { try { voices = synth ? synth.getVoices() : []; } catch (e) { voices = []; } }
  if (synth) { loadVoices(); if (synth.addEventListener) synth.addEventListener("voiceschanged", loadVoices); }
  function voiceFor(l) { for (var i = 0; i < voices.length; i++) if (String(voices[i].lang).toLowerCase().indexOf(l) === 0) return voices[i]; return null; }
  function canSpeak() { return !!(synth && window.SpeechSynthesisUtterance && (lang() === "en" || voiceFor("bn") || !voices.length)); }
  function stopSpeech() { try { if (synth) synth.cancel(); } catch (e) { /* ignore */ } if (el.listen) el.listen.classList.remove("is-on"); }
  function speak(title, text) {
    if (!canSpeak()) return;
    stopSpeech();
    var u = new SpeechSynthesisUtterance(title + ". " + text), l = lang(), v = voiceFor(l === "bn" ? "bn" : "en");
    u.lang = l === "bn" ? "bn-BD" : "en-US"; if (v) u.voice = v; u.rate = 0.9;
    u.onend = u.onerror = function () { if (el.listen) el.listen.classList.remove("is-on"); };
    if (el.listen) el.listen.classList.add("is-on");
    synth.speak(u);
  }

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
        '<div class="tr-choices" hidden></div>' +
        '<a class="tr-cta" hidden></a>' +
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
      choices: root.querySelector(".tr-choices"), cta: root.querySelector(".tr-cta"), dots: root.querySelector(".tr-dots"), listen: root.querySelector(".tr-listen"),
      back: root.querySelector(".tr-back"), next: root.querySelector(".tr-next"), auto: root.querySelector(".tr-auto") };
    el.x.addEventListener("click", function () { close(); });
    el.next.addEventListener("click", function () { go(1); });
    el.back.addEventListener("click", function () { go(-1); });
    el.listen.addEventListener("click", function () { if (el.listen.classList.contains("is-on")) stopSpeech(); else speakCurrent(); });
    el.auto.addEventListener("click", function () { var on = store(K_AUTO) !== "1"; store(K_AUTO, on ? "1" : "0"); paintAuto(); if (on) speakCurrent(); else stopSpeech(); });
    el.choices.addEventListener("click", function (e) { var b = e.target.closest("[data-pick]"); if (b) begin(b.getAttribute("data-pick")); });
    document.addEventListener("keydown", onKey, true);
    window.addEventListener("resize", queuePlace); window.addEventListener("scroll", queuePlace, true);
  }
  function onKey(e) {
    if (!root) return;
    if (e.key === "Escape") { e.preventDefault(); close(); return; }
    if (e.key === "ArrowRight" && !chooser) { go(1); return; }
    if (e.key === "ArrowLeft" && !chooser) { go(-1); return; }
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
    el.auto.querySelector(".tr-auto-t").textContent = say("নিজে নিজে পড়ে শোনাও", "Read every step aloud");
    el.auto.hidden = !canSpeak();
  }

  /* ---------- paint one step (also used again when the language is switched) */
  var cur = null;
  function paint(step, centered) {
    cur = { step: step, centered: centered };
    var tour = TOURS[tourId], n = tour.steps.length, last = idx === n - 1;
    chooser = false; el.choices.hidden = true;
    el.ico.className = "fa-solid " + (step.icon || "fa-circle-question");
    el.count.textContent = say("ধাপ ", "Step ") + digits(idx + 1) + " / " + digits(n);
    el.title.textContent = tx(step.title); el.text.textContent = tx(step.text);
    el.x.setAttribute("aria-label", say("বন্ধ করুন", "Close the tour"));
    el.back.hidden = idx === 0; el.back.querySelector("span").textContent = say("পিছনে", "Back");
    el.next.querySelector("span").textContent = last ? say("শেষ", "Finish") : say("পরের ধাপ", "Next");
    el.next.classList.toggle("is-finish", last);
    el.listen.querySelector("span").textContent = say("শুনুন", "Listen"); el.listen.hidden = !canSpeak();
    el.listen.setAttribute("aria-label", say("এই ধাপ পড়ে শোনান", "Read this step aloud"));
    if (step.cta) { el.cta.hidden = false; el.cta.textContent = tx({ bn: step.cta.bn, en: step.cta.en }); el.cta.setAttribute("href", step.cta.href); } else el.cta.hidden = true;
    el.dots.hidden = n > 14; el.dots.innerHTML = "";
    for (var i = 0; i < n; i++) { var d = document.createElement("span"); if (i === idx) d.className = "on"; else if (i < idx) d.className = "done"; el.dots.appendChild(d); }
    paintAuto();
  }
  function paintChooser() {
    chooser = true; cur = { chooser: true };
    el.ico.className = "fa-solid fa-route";
    el.count.textContent = say("ঘুরে দেখুন", "Take a tour");
    el.title.textContent = say("আপনি কে?", "Who are you?");
    el.text.textContent = say("একটি বেছে নিন। আমি ধাপে ধাপে দেখিয়ে দেব।", "Choose one and I will show you, step by step.");
    el.x.setAttribute("aria-label", say("বন্ধ করুন", "Close the tour"));
    el.cta.hidden = true; el.dots.hidden = true; el.back.hidden = true; el.next.hidden = true;
    el.listen.hidden = !canSpeak(); el.listen.querySelector("span").textContent = say("শুনুন", "Listen");
    el.choices.hidden = false; el.choices.innerHTML = "";
    CHOICES.forEach(function (c) {
      var b = document.createElement("button"); b.type = "button"; b.className = "tr-choice"; b.setAttribute("data-pick", c.id);
      b.innerHTML = '<span class="tr-ico"><i class="fa-solid ' + c.icon + '" aria-hidden="true"></i></span><span><b></b><small></small></span>';
      b.querySelector("b").textContent = tx(c.title); b.querySelector("small").textContent = tx(c.sub);
      el.choices.appendChild(b);
    });
    paintAuto();
  }
  function speakCurrent() { if (el.title) speak(el.title.textContent, el.choices.hidden ? el.text.textContent : el.text.textContent); }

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
    el.next.hidden = false; paint(step, centered);
    document.body.classList.add("tr-open");
    if (target) { try { target.scrollIntoView({ block: "center", behavior: "auto" }); } catch (e) { /* ignore */ } }
    place(); reveal(); setTimeout(function () { place(); reveal(); setTimeout(place, 350); }, 60);
    try { el.next.focus({ preventScroll: true }); } catch (e) { /* ignore */ }
    if (store(K_AUTO) === "1" && canSpeak()) speak(el.title.textContent, el.text.textContent);
  }
  function go(d) {
    stopSpeech();
    var tour = TOURS[tourId]; if (!tour) return;
    if (d > 0 && idx >= tour.steps.length - 1) return finish();
    show(idx + d);
  }
  function begin(id) { if (!TOURS[id]) return; tourId = id; navFor = -1; stopSpeech(); el.next && (el.next.hidden = false); show(0); }
  function finish() { store(K_DONE + "_" + tourId, "1"); close(true); }
  function close(done) {
    stopSpeech(); store(K_STATE, null);
    if (root) { document.removeEventListener("keydown", onKey, true); window.removeEventListener("resize", queuePlace); window.removeEventListener("scroll", queuePlace, true); root.remove(); root = null; el = {}; }
    document.body.classList.remove("tr-open"); target = null; chooser = false; tourId = null;
    if (opener && document.contains(opener) && !done) { try { opener.focus({ preventScroll: true }); } catch (e) { /* ignore */ } }
  }

  /* ---------- starting */
  function defaultTour() { return ROLE === "farmer" ? "farmer" : ROLE === "customer" ? "customer" : null; }
  function start(id) {
    if (ROLE === "admin") return;
    closePhoneMenu(); build();
    var pick = id || defaultTour();
    if (pick && TOURS[pick]) return begin(pick);
    tourId = null; idx = 0; document.body.classList.add("tr-open");
    target = null; el.next.hidden = true; paintChooser(); place();
    try { el.card.focus({ preventScroll: true }); } catch (e) { /* ignore */ }
    if (store(K_AUTO) === "1" && canSpeak()) speakCurrent();
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest("[data-cb-tour-start]"); if (!b) return;
    e.preventDefault(); opener = b; start(b.getAttribute("data-cb-tour"));
  });

  /* a gentle one-time invitation (home page and the person's own dashboard only) */
  function invite() {
    if (ROLE === "admin" || store(K_PROMPT) || loadState() || root) return;
    var p = location.pathname; if (p !== "/" && p !== "/farmer" && p !== "/customer") return;
    var box = document.createElement("div"); box.className = "tr-invite"; box.setAttribute("role", "region");
    box.innerHTML = '<span class="tr-ico"><i class="fa-solid fa-route" aria-hidden="true"></i></span><div><b></b><p></p></div>' +
      '<div class="tr-invite-acts"><button type="button" class="tr-yes"></button><button type="button" class="tr-no"></button></div>';
    function words() {
      box.setAttribute("aria-label", say("সাইট ঘুরে দেখুন", "Take a tour"));
      box.querySelector("b").textContent = say("প্রথমবার এসেছেন?", "First time here?");
      box.querySelector("p").textContent = say("এক মিনিটে সাইটটি ঘুরে দেখুন।", "Take a one-minute tour of the site.");
      box.querySelector(".tr-yes").textContent = say("হ্যাঁ, দেখান", "Yes, show me"); box.querySelector(".tr-no").textContent = say("পরে", "Later");
    }
    words();
    box.querySelector(".tr-yes").addEventListener("click", function () { store(K_PROMPT, "1"); box.remove(); opener = null; start(null); });
    box.querySelector(".tr-no").addEventListener("click", function () { store(K_PROMPT, "1"); box.remove(); });
    setTimeout(function () { if (!root && !store(K_PROMPT)) document.body.appendChild(box); }, 2500);
    new MutationObserver(words).observe(document.documentElement, { attributes: true, attributeFilter: ["data-lang"] });
  }

  /* ---------- carry on after a page change; follow the language switch */
  function boot() {
    var s = loadState();
    if (s && ROLE !== "admin") { tourId = s.id; navFor = s.nav; build(); show(s.i); } else invite();
    new MutationObserver(function () { if (!root || !tourId && !chooser) return; if (chooser) paintChooser(); else if (cur && cur.step) paint(cur.step, cur.centered); })
      .observe(document.documentElement, { attributes: true, attributeFilter: ["data-lang"] });
  }
  window.cbTour = { start: start, close: close };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot); else boot();
})();
