/* ChashiBondhu AI chat (Fosholi now; Dr. Krishi reuses it in AI-2).
 * - Real streaming: the server sends one JSON per line, each a sentence that already passed the safety guards.
 * - No technical status text: only a small "typing" dots bubble while waiting.
 * - Voice in: Web Speech API (bn-BD). The text goes into the box for review; the farmer presses Send.
 * - Voice out: speechSynthesis with a Bangla voice, sentence by sentence; play / pause / stop / replay.
 * Each page has its own state (data-assistant), so Fosholi and Dr. Krishi never share a voice session. */
(function () {
  "use strict";
  var app = document.getElementById("aiApp");
  if (!app) return;
  var ASSISTANT = app.dataset.assistant, ASK = app.dataset.ask, NEW = app.dataset.new;
  var log = document.getElementById("aiLog"), form = document.getElementById("aiForm");
  var box = document.getElementById("aiQ"), statusEl = app.querySelector("[data-ai-status]");
  var csrfMeta = document.querySelector('meta[name="csrf-token"]');
  var CSRF = csrfMeta ? csrfMeta.content : "";
  var busy = false, lastQuestion = "";

  function tt(bn, en) {
    var f = document.createDocumentFragment();
    var a = document.createElement("span"); a.className = "lang-bn"; a.textContent = bn;
    var b = document.createElement("span"); b.className = "lang-en"; b.textContent = en;
    f.appendChild(a); f.appendChild(b); return f;
  }
  function el(tag, cls, text) {
    var e = document.createElement(tag); if (cls) e.className = cls;
    if (text != null) e.textContent = text; return e;
  }
  function scroll() { window.scrollTo({ top: document.body.scrollHeight, behavior: "smooth" }); }
  function say(bn, en, isErr) {
    statusEl.textContent = ""; statusEl.appendChild(tt(bn, en));
    statusEl.classList.toggle("ai-err", !!isErr);
  }

  var ERR = {
    too_many: ["এক ঘণ্টায় অনেক প্রশ্ন হয়েছে। একটু পরে আবার চেষ্টা করুন।", "Too many questions this hour. Try again later."],
    ai_busy: ["এখন অনেক প্রশ্ন আসছে। এক মিনিট পরে আবার চেষ্টা করুন।", "Many questions right now. Try again in a minute."],
    ai_down: ["সহায়ক এখন চালু নেই। পরে চেষ্টা করুন।", "The assistant is not available now. Try later."],
    ai_error: ["উত্তর আনতে সমস্যা হয়েছে।", "Something went wrong getting the answer."],
    net: ["ইন্টারনেট সংযোগ পাওয়া যাচ্ছে না।", "No internet connection."],
    question_length: ["২ থেকে ৫০০ অক্ষরে প্রশ্ন লিখুন।", "Write 2 to 500 characters."],
    not_allowed: ["এই সহায়ক শুধু কৃষক ও অ্যাডমিনের জন্য।", "This assistant is for farmers and admins only."]
  };

  /* ------------------------------------------------------------ bot message */
  function BotMessage() {
    this.node = el("div", "ai-msg ai-bot");
    this.dots = el("span", "ai-dots"); this.dots.setAttribute("aria-label", "…");
    this.dots.appendChild(el("i")); this.dots.appendChild(el("i")); this.dots.appendChild(el("i"));
    this.node.appendChild(this.dots);
    this.ver = el("div"); this.adv = null; this.advList = null; this.sentences = [];
    this.node.appendChild(this.ver);
    log.appendChild(this.node); scroll();
  }
  BotMessage.prototype.stopDots = function () { if (this.dots) { this.dots.remove(); this.dots = null; } };
  BotMessage.prototype.add = function (ev) {
    this.stopDots();
    this.sentences.push(ev.text);
    if (ev.part === "verified") {
      var p = el("p", null, ev.text);
      (ev.cites || []).forEach(function (n) { p.appendChild(el("span", "ai-cite", "[" + n + "]")); });
      this.ver.appendChild(p);
    } else if (/[?？]\s*$/.test(ev.text)) {
      var q = el("p", "ai-q"); q.appendChild(el("i", "fa-solid fa-circle-question")); q.appendChild(document.createTextNode(" " + ev.text));
      this.node.appendChild(q);
    } else {
      if (!this.adv) {
        this.adv = el("div"); var h = el("h4"); h.appendChild(el("i", "fa-solid fa-lightbulb")); h.appendChild(document.createTextNode(" "));
        h.appendChild(tt("পরামর্শ", "Advice")); this.adv.appendChild(h);
        this.advList = el("ul"); this.adv.appendChild(this.advList); this.node.appendChild(this.adv);
      }
      this.advList.appendChild(el("li", null, ev.text));
    }
    scroll();
  };
  BotMessage.prototype.done = function (ev) {
    this.stopDots();
    if (ev.fallback) { this.node.appendChild(el("p", null, ev.fallback)); this.sentences.push(ev.fallback); }
    if (ev.safety) {
      var s = el("p", "ai-safe"); s.appendChild(el("i", "fa-solid fa-triangle-exclamation"));
      s.appendChild(document.createTextNode(" " + ev.safety)); this.node.appendChild(s); this.sentences.push(ev.safety);
    }
    if (ev.sources && ev.sources.length) {
      var src = el("div", "ai-src");
      ev.sources.forEach(function (x) {
        var chip = el("span"); chip.title = x.excerpt || "";
        chip.appendChild(tt("হাতবই · পৃ. " + (x.printed_page || x.pdf_page), "Handbook · p. " + (x.printed_page || x.pdf_page)));
        src.appendChild(chip);
      });
      this.node.appendChild(src);
    }
    this.actions(ev.message_id);
  };
  BotMessage.prototype.fail = function (code, question) {
    this.stopDots();
    var m = ERR[code] || ERR.ai_error, p = el("p", "ai-err"); p.appendChild(tt(m[0], m[1]));
    this.node.appendChild(p);
    if (question && code !== "too_many" && code !== "not_allowed") {
      var b = el("button", "cb-mini"); b.type = "button";
      b.appendChild(el("i", "fa-solid fa-rotate-right")); b.appendChild(tt(" আবার চেষ্টা", " Try again"));
      var self = this;
      b.addEventListener("click", function () { self.node.remove(); ask(question, true); });
      this.node.appendChild(b);
    }
  };
  BotMessage.prototype.actions = function (mid) {
    var bar = el("div", "ai-acts"), sentences = this.sentences;
    bar.appendChild(speakerButton(function () { return sentences; }));
    if (mid) {
      [[true, "fa-thumbs-up", "কাজে লেগেছে", "Helpful"], [false, "fa-thumbs-down", "কাজে লাগেনি", "Not helpful"]].forEach(function (f) {
        var b = el("button", "cb-mini"); b.type = "button"; b.setAttribute("aria-label", f[3]);
        b.appendChild(el("i", "fa-solid " + f[1]));
        b.addEventListener("click", function () {
          fetch("/app/ai/feedback", { method: "POST", credentials: "same-origin",
            headers: { "Content-Type": "application/json", "X-CSRF-Token": CSRF },
            body: JSON.stringify({ message_id: mid, helpful: f[0] }) }).catch(function () {});
          bar.querySelectorAll(".fa-thumbs-up,.fa-thumbs-down").forEach(function (i) { i.parentNode.disabled = true; });
          b.classList.add("main");
        });
        bar.appendChild(b);
      });
    }
    this.node.appendChild(bar);
  };

  /* ------------------------------------------------------------ ask (real stream) */
  function ask(q, retry) {
    if (busy) return;
    busy = true; lastQuestion = q; say("", "");
    if (!retry) { log.appendChild(el("div", "ai-msg ai-me", q)); }
    var bot = new BotMessage(), got = false;
    fetch(ASK, { method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": CSRF, "Accept": "application/x-ndjson" },
      body: JSON.stringify({ question: q }) })
      .then(function (res) {
        if (!res.ok) {
          return res.json().catch(function () { return {}; }).then(function (j) { bot.fail(j.detail || "ai_error", q); });
        }
        var reader = res.body.getReader(), dec = new TextDecoder(), buf = "";
        function handle(line) {
          if (!line.trim()) return;
          var ev; try { ev = JSON.parse(line); } catch (e) { return; }
          if (ev.t === "s") { got = true; bot.add(ev); }
          else if (ev.t === "done") { got = true; bot.done(ev); }
          else if (ev.t === "error") { bot.fail(ev.code, q); }
        }
        function pump() {
          return reader.read().then(function (r) {
            if (r.done) { handle(buf); if (!got && !bot.node.querySelector(".ai-err")) bot.fail("ai_error", q); return; }
            buf += dec.decode(r.value, { stream: true });
            var parts = buf.split("\n"); buf = parts.pop();
            parts.forEach(handle);
            return pump();
          });
        }
        return pump();
      })
      .catch(function () { bot.fail("net", q); })
      .then(function () { busy = false; box.focus(); });
  }

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    var q = box.value.replace(/\s+/g, " ").trim();
    if (q.length < 2 || busy) return;
    box.value = ""; stopSpeaking(); ask(q, false);
  });
  box.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); form.requestSubmit ? form.requestSubmit() : form.submit(); }
  });
  app.querySelector("[data-ai-new]").addEventListener("click", function () {
    stopSpeaking();
    fetch(NEW, { method: "POST", credentials: "same-origin", headers: { "X-CSRF-Token": CSRF } })
      .finally(function () { window.location.reload(); });
  });

  /* ------------------------------------------------------------ voice in (speech to text) */
  var SR = window.SpeechRecognition || window.webkitSpeechRecognition, rec = null, listening = false;
  var mic = app.querySelector("[data-ai-mic]");
  if (!SR) {
    mic.addEventListener("click", function () {
      say("এই ব্রাউজারে কথা বলে লেখা যায় না। Chrome ব্যবহার করুন।", "Voice typing is not supported in this browser. Use Chrome.", true);
    });
  } else {
    mic.addEventListener("click", function () {
      if (listening) { rec.stop(); return; }
      stopSpeaking();
      rec = new SR(); rec.lang = "bn-BD"; rec.interimResults = true; rec.maxAlternatives = 1;
      var base = box.value ? box.value + " " : "";
      rec.onresult = function (e) {
        var text = "";
        for (var i = 0; i < e.results.length; i++) text += e.results[i][0].transcript;
        box.value = (base + text).slice(0, 500);
      };
      rec.onerror = function (e) {
        var denied = e.error === "not-allowed" || e.error === "service-not-allowed";
        say(denied ? "মাইক্রোফোনের অনুমতি দিন।" : "কথা বোঝা যায়নি, আবার বলুন।",
            denied ? "Please allow the microphone." : "Could not hear clearly, please try again.", true);
      };
      rec.onend = function () {
        listening = false; mic.classList.remove("ai-listen");
        if (box.value.trim()) say("লেখাটা দেখে ঠিক থাকলে পাঠান চাপুন।", "Check the text, then press Send.");
      };
      listening = true; mic.classList.add("ai-listen");
      say("বলুন… (শেষ হলে আবার মাইক চাপুন)", "Speak… (press the mic again when done)");
      try { rec.start(); } catch (e) { listening = false; mic.classList.remove("ai-listen"); }
    });
  }

  /* ------------------------------------------------------------ voice out (text to speech) */
  var synth = window.speechSynthesis, speaking = null;
  function bnVoice() {
    if (!synth) return null;
    var v = synth.getVoices();
    return v.find(function (x) { return /^bn([-_]|$)/i.test(x.lang); }) || null;
  }
  if (synth && synth.onvoiceschanged !== undefined) synth.onvoiceschanged = function () {};
  function stopSpeaking() {
    if (synth) synth.cancel();
    if (speaking) { speaking.reset(); speaking = null; }
  }
  window.addEventListener("pagehide", stopSpeaking);

  function speakerButton(getSentences) {
    var wrap = el("span"), play = el("button", "cb-mini"), stop = el("button", "cb-mini");
    play.type = stop.type = "button";
    var icon = el("i", "fa-solid fa-volume-high"); play.appendChild(icon); play.setAttribute("aria-label", "শুনুন / Listen");
    stop.appendChild(el("i", "fa-solid fa-stop")); stop.setAttribute("aria-label", "থামান / Stop"); stop.hidden = true;
    var state = { idle: true, paused: false, i: 0 };
    var ctl = { reset: function () { state.idle = true; state.paused = false; state.i = 0; icon.className = "fa-solid fa-volume-high"; stop.hidden = true; } };
    function next(list, voice) {
      if (state.idle || state.i >= list.length) { ctl.reset(); speaking = null; return; }
      var u = new SpeechSynthesisUtterance(list[state.i]); u.lang = voice.lang || "bn-BD"; u.rate = 0.95;
      try { u.voice = voice; } catch (e) { /* lang alone still picks the Bangla voice */ }
      u.onend = function () { if (!state.idle && !state.paused) { state.i++; next(list, voice); } };
      u.onerror = function () { ctl.reset(); speaking = null; };
      synth.speak(u);
    }
    play.addEventListener("click", function () {
      if (!synth) { say("এই ব্রাউজারে পড়ে শোনানো যায় না।", "This browser cannot read aloud.", true); return; }
      var voice = bnVoice();
      if (!voice) {
        say("এই ডিভাইসে বাংলা কণ্ঠ নেই। Android-এ Chrome বা বাংলা ভয়েস চালু করা কম্পিউটারে চেষ্টা করুন।",
            "No Bangla voice on this device. Try Chrome on Android or install a Bangla voice.", true);
        return;
      }
      if (!state.idle && !state.paused) { synth.pause(); state.paused = true; icon.className = "fa-solid fa-play"; return; }
      if (state.paused) { synth.resume(); state.paused = false; icon.className = "fa-solid fa-pause"; return; }
      stopSpeaking();
      state.idle = false; state.i = 0; speaking = ctl; icon.className = "fa-solid fa-pause"; stop.hidden = false;
      next(getSentences().filter(function (s) { return s && s.trim(); }), voice);
    });
    stop.addEventListener("click", function () { stopSpeaking(); });
    wrap.appendChild(play); wrap.appendChild(stop);
    return wrap;
  }

  /* history messages get a speaker too */
  log.querySelectorAll('[data-history="1"]').forEach(function (n) {
    var sentences = Array.prototype.map.call(n.querySelectorAll("p"), function (p) { return p.textContent; });
    var bar = el("div", "ai-acts"); bar.appendChild(speakerButton(function () { return sentences; })); n.appendChild(bar);
  });

  if (app.dataset.start) { ask(app.dataset.start, false); history.replaceState(null, "", location.pathname); }
})();
