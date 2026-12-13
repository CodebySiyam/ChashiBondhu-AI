/* News list: the "All / Video / Article" buttons filter the cards right in the browser. */
(function () {
  "use strict";
  var box = document.querySelector("[data-news]");
  if (!box) return;
  var cards = Array.prototype.slice.call(box.querySelectorAll(".cb-ncard"));
  var chips = Array.prototype.slice.call(box.querySelectorAll(".cb-newschips button"));
  chips.forEach(function (b) {
    b.addEventListener("click", function () {
      var k = b.getAttribute("data-kind");
      chips.forEach(function (x) { x.setAttribute("aria-pressed", String(x === b)); });
      cards.forEach(function (c) { c.hidden = !(k === "all" || c.getAttribute("data-kind") === k); });
    });
  });
})();
