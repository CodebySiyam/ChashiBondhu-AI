/* Guest AI demo on the home page (UI-3). Shows / hides the texts the page already has, sends the question
   to /app/demo/ask and shows the answer. Every limit is checked on the server (ai_demo.py); this file only
   follows the counter the server sends back. No question or answer is stored in the browser. */
(function () {
  "use strict";
  var box = document.querySelector("[data-demo]");
  var form = document.querySelector("[data-demo-form]");
  if (!box || !form) return;
  var input = form.querySelector("input[name=q]");
  var send = form.querySelector("[data-demo-send]");
  var photo = form.querySelector("[data-demo-photo]");
  var startBtn = box.querySelector("[data-demo-start]");
  var out = box.querySelector("[data-demo-out]");
  var card = box.querySelector("[data-demo-card]");
  var state = box.getAttribute("data-state") || "default";
  var csrf = box.getAttribute("data-csrf") || "";
  var busy = false;

  function q(sel) { return box.querySelector(sel); }
  function live() { return state === "on" || state === "left2" || state === "left1"; }
  function msgHtml(key) { var m = q('[data-demo-msg="' + key + '"]'); return m ? m.innerHTML : ""; }
  function both(bn, en) {               /* two language spans built safely (textContent, never innerHTML) */
    var f = document.createDocumentFragment();
    [["lang-bn", bn], ["lang-en", en]].forEach(function (p) {
      var s = document.createElement("span"); s.className = p[0]; s.textContent = p[1]; f.appendChild(s);
    });
    return f;
  }
  function bnDigits(s) { return String(s).replace(/[0-9]/g, function (d) { return "০১২৩৪৫৬৭৮৯"[d]; }); }

  function stateFromLeft(left) {
    left = Number(left);
    if (left >= 3) return "on";
    if (left === 2) return "left2";
    if (left === 1) return "left1";
    return "done";
  }

  function show() {
    box.setAttribute("data-state", state);
    box.querySelectorAll("[data-notice]").forEach(function (el) { el.hidden = el.getAttribute("data-notice") !== state; });
    startBtn.hidden = state !== "default";
    q("[data-demo-login]").hidden = !(state === "done" || state === "after" || state === "limit");
    q("[data-demo-ex]").hidden = !live();
    if (photo) photo.hidden = live();                  /* the demo is text only: no photo diagnosis for guests */
    box.querySelectorAll("[data-demo-q]").forEach(function (b) { b.disabled = busy; });
    if (send) send.disabled = busy;
    if (input) input.readOnly = busy;
    card.setAttribute("aria-busy", busy ? "true" : "false");
  }

  function message(key, bad) {
    var m = q("[data-demo-out-msg]");
    if (!key) { m.hidden = true; m.innerHTML = ""; return; }
    m.innerHTML = msgHtml(key);                        /* server-rendered text of this page */
    m.classList.toggle("bad", !!bad);
    m.hidden = false;
  }

  function post(url, body) {
    return fetch(url, {
      method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf, "Accept": "application/json" },
      body: JSON.stringify(body || {})
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (data) { return { status: r.status, data: data }; });
    });
  }

  function renderAnswer(data) {
    var a = q("[data-demo-out-a]");
    a.textContent = "";
    var lines = Array.isArray(data.lines) ? data.lines : [];
    if (!lines.length && data.answer) {
      lines = String(data.answer).split("\n").map(function (t) { return { blk: "p", "new": true, text: t }; });
    }
    var list = null, para = null;
    lines.forEach(function (ln) {
      var text = String(ln.text || "").trim();
      if (!text) return;
      if (ln.blk === "ul" || ln.blk === "ol") {
        if (!list || list.tagName.toLowerCase() !== ln.blk) { list = document.createElement(ln.blk); a.appendChild(list); }
        if (ln["new"] || !list.lastChild) {
          var li = document.createElement("li"); li.textContent = text; list.appendChild(li);
        } else {
          list.lastChild.textContent += " " + text;     /* the same list item continues */
        }
        para = null;
        return;
      }
      list = null;
      if (ln.blk === "h") { var h = document.createElement("p"); h.className = "cb-demo-h"; h.textContent = text; a.appendChild(h); para = null; return; }
      if (para && !ln["new"]) { para.textContent += " " + text; return; }
      para = document.createElement("p"); para.textContent = text; a.appendChild(para);
    });
    if (data.safety && a.textContent.indexOf(data.safety) === -1) {
      var s = document.createElement("p"); s.className = "cb-demo-safety"; s.textContent = data.safety; a.appendChild(s);
    }
    var src = q("[data-demo-out-src]"), srcText = q("[data-demo-out-src-text]");
    var sources = Array.isArray(data.sources) ? data.sources : [];
    srcText.textContent = "";
    if (sources.length) {
      var pages = [];
      sources.forEach(function (x) { if (x.page != null && pages.indexOf(String(x.page)) === -1) pages.push(String(x.page)); });
      var name = String(sources[0].source || "");
      var label = document.createElement("span"); label.innerHTML = msgHtml("source"); srcText.appendChild(label);
      srcText.appendChild(document.createTextNode(" " + name + " — "));
      var word = document.createElement("span"); word.innerHTML = msgHtml("page"); srcText.appendChild(word);
      srcText.appendChild(document.createTextNode(" "));
      srcText.appendChild(both(bnDigits(pages.join(", ")), pages.join(", ")));
      src.hidden = false;
    } else {
      src.hidden = true;
    }
  }

  function startDemo(focus) {
    if (state !== "default") { if (focus && input) input.focus(); return; }
    startBtn.disabled = true;
    post("/app/demo/start").then(function (r) {
      startBtn.disabled = false;
      if (r.status === 200) {
        state = stateFromLeft(r.data.left);
        if (state === "done") state = "after";         /* already used in an earlier visit */
        show();
        if (focus && input && live()) input.focus();
      } else {
        out.hidden = false; q("[data-demo-out-q]").textContent = ""; q("[data-demo-out-a]").textContent = "";
        q("[data-demo-out-src]").hidden = true; message("error", true);
      }
    }).catch(function () {
      startBtn.disabled = false;
      out.hidden = false; message("error", true);
    });
  }

  function ask(question) {
    if (busy) { message("busy"); return; }
    question = String(question || "").replace(/\s+/g, " ").trim();
    out.hidden = false;
    q("[data-demo-out-q]").textContent = question;
    q("[data-demo-out-a]").textContent = "";
    q("[data-demo-out-src]").hidden = true;
    if (question.length < 2) { message("short", true); return; }
    busy = true; show(); message("wait");
    out.scrollIntoView({ block: "nearest" });
    post("/app/demo/ask", { question: question }).then(function (r) {
      busy = false;
      var d = r.data || {};
      if (r.status === 200) {
        renderAnswer(d);
        message(d.counted ? "" : "unclear", false);
        state = stateFromLeft(d.left);
        if (d.counted && input) input.value = "";
      } else if (r.status === 429 && d.detail === "demo_used") {
        message(""); out.hidden = true; state = "done";
      } else if (r.status === 429 && d.detail === "demo_limit") {
        message(""); out.hidden = true; state = "limit";
      } else if (r.status === 422) {
        message("short", true);
      } else if (r.status === 409) {
        message("busy");
      } else {
        message("error", true);
        if (typeof d.left === "number") state = stateFromLeft(d.left);
      }
      show();
    }).catch(function () {
      busy = false; message("error", true); show();
    });
  }

  form.addEventListener("submit", function (e) {
    if (!live()) return;                               /* demo off or used: normal form -> farmer login */
    e.preventDefault();
    ask(input ? input.value : "");
  });
  startBtn.addEventListener("click", function () { startDemo(true); });
  box.querySelectorAll("[data-demo-q]").forEach(function (b) {
    b.addEventListener("click", function () {
      if (!live()) return;
      if (input) input.value = b.getAttribute("data-demo-q");
      ask(b.getAttribute("data-demo-q"));
    });
  });
  /* hero "AI সহায়তা" button: move to the question box and put the cursor in it */
  document.querySelectorAll("[data-demo-goto]").forEach(function (a) {
    a.addEventListener("click", function (e) {
      var target = document.getElementById("ai-ask");
      if (!target) return;
      e.preventDefault();
      target.scrollIntoView({ block: "center" });
      if (input) input.focus({ preventScroll: true });
    });
  });

  show();
})();
