/* Admin sign-in helpers: phone format hint, Caps Lock warning, remember the phone number (this device only),
   "signing in…" state, focus the first empty field. The server still checks everything. No password is ever stored. */
(function () {
  "use strict";
  var form = document.querySelector("[data-adm-login]");
  if (!form) return;
  var phone = form.querySelector("#phone"), pw = form.querySelector("#password");
  var hint = form.querySelector("[data-adm-phone-hint]"), caps = form.querySelector("[data-adm-caps]");
  var remember = form.querySelector("[data-adm-remember]"), btn = form.querySelector("[data-adm-submit]");
  var KEY = "cb_adm_phone";
  var en = function () { return window.cbLang ? window.cbLang() === "en" : false; };
  var get = function () { try { return localStorage.getItem(KEY); } catch (e) { return null; } };
  var put = function (v) { try { v ? localStorage.setItem(KEY, v) : localStorage.removeItem(KEY); } catch (e) { /* private mode */ } };

  /* Bangla digits -> English, drop spaces / dashes, accept +880 and 880 */
  var clean = function (v) {
    return String(v).replace(/[০-৯]/g, function (d) { return "০১২৩৪৫৬৭৮৯".indexOf(d); }).replace(/[\s\-()]/g, "").replace(/^\+?880/, "0");
  };
  var check = function (final) {
    var v = clean(phone.value);
    hint.className = "cb-fhint";
    if (!v) { hint.textContent = ""; return true; }
    if (/^01[3-9]\d{8}$/.test(v)) { hint.classList.add("is-ok"); hint.textContent = en() ? "Looks good" : "ঠিক আছে"; return true; }
    if (final || v.length >= 11) {
      hint.classList.add("is-bad");
      hint.textContent = en() ? "A Bangladeshi mobile number has 11 digits, like 017XXXXXXXX." : "মোবাইল নম্বর ১১ সংখ্যার হয়, যেমন ০১৭XXXXXXXX।";
      return false;
    }
    hint.textContent = en() ? (11 - v.length) + " more digits" : window.cbNum(11 - v.length) + " সংখ্যা বাকি";
    return false;
  };
  phone.addEventListener("input", function () { check(false); });
  phone.addEventListener("blur", function () { check(true); });

  /* Caps Lock */
  var capsOn = function (e) { if (e.getModifierState) caps.hidden = !e.getModifierState("CapsLock"); };
  pw.addEventListener("keydown", capsOn); pw.addEventListener("keyup", capsOn); pw.addEventListener("blur", function () { caps.hidden = true; });

  /* remembered number */
  var saved = get();
  if (saved && !phone.value) { phone.value = saved; remember.checked = true; check(false); }
  else if (saved) { remember.checked = true; }

  /* submit */
  var label = btn.querySelector("[data-adm-submit-txt]"), icon = btn.querySelector("i"), original = label.innerHTML, iconCls = icon.className;
  var reset = function () { btn.classList.remove("is-busy"); btn.disabled = false; label.innerHTML = original; icon.className = iconCls; };
  form.addEventListener("submit", function (e) {
    if (!phone.value.trim() || !pw.value) {
      e.preventDefault(); form.classList.remove("is-shake"); void form.offsetWidth; form.classList.add("is-shake");
      (phone.value.trim() ? pw : phone).focus(); return;
    }
    if (!check(true)) { e.preventDefault(); form.classList.remove("is-shake"); void form.offsetWidth; form.classList.add("is-shake"); phone.focus(); return; }
    phone.value = clean(phone.value);                          /* send a clean number */
    put(remember.checked ? phone.value : "");
    setTimeout(function () {
      btn.classList.add("is-busy"); btn.disabled = true; icon.className = "fa-solid fa-spinner fa-spin";
      label.textContent = en() ? "Signing in…" : "লগইন হচ্ছে…";
    }, 0);
  });
  window.addEventListener("pageshow", reset);                  /* back button after a failed login */

  /* focus the first empty field (after an error, the password) */
  (phone.value ? pw : phone).focus();
})();
