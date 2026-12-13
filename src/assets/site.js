// Kleine Bewegungen für alle Seiten. Ohne Skript bleibt alles sichtbar.
(function () {
  "use strict";
  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  document.documentElement.classList.add("js");

  // Auftritt: Teile eines Abschnitts nacheinander
  var items = document.querySelectorAll("[data-in]");
  if (!("IntersectionObserver" in window) || reduce) {
    items.forEach(function (el) { el.classList.add("in"); });
  } else {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (!e.isIntersecting) return;
        var el = e.target;
        var delay = parseInt(el.getAttribute("data-in") || "0", 10);
        setTimeout(function () { el.classList.add("in"); }, delay);
        io.unobserve(el);
      });
    }, { rootMargin: "0px 0px -8% 0px" });
    items.forEach(function (el) { io.observe(el); });
  }

  // Zookie wechselt langsam die Laune (Überblendung)
  var stage = document.querySelector("[data-crossfade]");
  if (stage && !reduce) {
    var imgs = stage.querySelectorAll("img");
    var i = 0, timer = null;
    var next = function () {
      imgs[i].classList.remove("on");
      i = (i + 1) % imgs.length;
      imgs[i].classList.add("on");
    };
    var start = function () { if (!timer) timer = setInterval(next, 5600); };
    var stop = function () { clearInterval(timer); timer = null; };
    document.addEventListener("visibilitychange", function () { document.hidden ? stop() : start(); });
    start();
  }

  // Beispiel-Rechnungen mit Reitern
  var ex = document.querySelector("[data-examples]");
  if (ex) {
    var tabs = ex.querySelectorAll("[role=tab]");
    var select = function (tab) {
      tabs.forEach(function (t) { t.setAttribute("aria-selected", t === tab ? "true" : "false"); t.tabIndex = t === tab ? 0 : -1; });
      var key = tab.getAttribute("data-key");
      ex.querySelectorAll("[data-panel]").forEach(function (p) { p.hidden = p.getAttribute("data-panel") !== key; });
      ex.querySelectorAll(".sq img").forEach(function (im) { im.classList.toggle("on", im.getAttribute("data-key") === key); });
      var link = ex.querySelector("[data-own]");
      if (link) link.href = link.getAttribute("data-base") + "?geraet=" + key;
    };
    tabs.forEach(function (t, idx) {
      t.addEventListener("click", function () { select(t); });
      t.addEventListener("keydown", function (e) {
        var d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
        if (!d) return;
        var n = tabs[(idx + d + tabs.length) % tabs.length];
        n.focus(); select(n);
      });
    });
  }
})();
