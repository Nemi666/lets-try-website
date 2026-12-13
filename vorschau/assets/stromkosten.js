// Stromkosten-Rechner – rechnet komplett im Browser, speichert nichts.
(function () {
  "use strict";
  var PRESETS = window.STROM_PRESETS || [];
  var DOENER = 8; // € pro Döner, für den Vergleich
  var WEEKS = 365 / 7;

  var $ = function (id) { return document.getElementById(id); };
  var eur = new Intl.NumberFormat("de-DE", { style: "currency", currency: "EUR" });
  var num1 = new Intl.NumberFormat("de-DE", { maximumFractionDigits: 1 });
  var num0 = new Intl.NumberFormat("de-DE", { maximumFractionDigits: 0 });

  var sel = $("geraet"), w = $("watt"), h = $("stunden"), m = $("minuten"),
      d = $("tage"), p = $("preis");
  if (!sel) return;
  var list = [];

  PRESETS.forEach(function (pr) {
    var o = document.createElement("option");
    o.value = pr.id; o.textContent = pr.name;
    sel.appendChild(o);
  });

  function val(el, fallback) {
    var v = parseFloat(String(el.value).replace(",", "."));
    return isFinite(v) && v >= 0 ? v : fallback;
  }
  function preset(id) { return PRESETS.filter(function (x) { return x.id === id; })[0]; }

  function applyPreset(id) {
    var pr = preset(id) || PRESETS[0];
    sel.value = pr.id;
    w.value = pr.w;
    h.value = Math.floor(pr.min / 60);
    m.value = pr.min % 60;
    d.value = pr.days;
    var tip = $("geraete-tipp");
    if (pr.tip) { tip.hidden = false; $("geraete-tipp-text").textContent = pr.tip; }
    else { tip.hidden = true; }
    calc();
  }

  function compute() {
    var watt = val(w, 0);
    var hours = Math.min(val(h, 0) + val(m, 0) / 60, 24);
    var days = Math.min(Math.max(val(d, 7), 0), 7);
    var price = val(p, 37) / 100;
    var kwhYear = watt * hours / 1000 * days * WEEKS;
    var costYear = kwhYear * price;
    return { watt: watt, hours: hours, days: days, price: price, kwhYear: kwhYear,
             costYear: costYear, costMonth: costYear / 12, costDay: costYear / 365 };
  }

  function verdict(cost) {
    if (cost < 10) return ["zookie-lacht-traenen", "Peanuts!", "Darüber lacht Zookie nur. Hier lohnt sich Sparen kaum."];
    if (cost < 40) return ["zookie-neutral", "Geht klar.", "Kein großer Brocken, aber auch nicht nichts."];
    if (cost < 120) return ["zookie-skeptisch", "Läppert sich.", "Ein Blick auf Nutzung oder Gerät kann sich lohnen."];
    if (cost < 300) return ["zookie-arme-verschraenkt", "Nicht amused.", "Ein echter Kostenfaktor. Sparpotenzial prüfen!"];
    return ["zookie-geschockt", "Autsch!", "Richtig viel Geld im Jahr. Hier steckt das größte Sparpotenzial."];
  }

  function nutzung(r) {
    var mins = Math.round(r.hours * 60);
    var t = mins >= 60 ? num1.format(mins / 60) + " Std." : mins + " Min.";
    return t + " × " + num0.format(r.days) + " Tage/Woche";
  }

  function calc() {
    var r = compute();
    var pr = preset(sel.value);
    $("bon-geraet").textContent = pr && pr.id !== "eigen" ? pr.name : "Eigenes Gerät";
    $("bon-watt").textContent = num0.format(r.watt) + " W";
    $("bon-nutzung").textContent = nutzung(r);
    $("bon-kwh").textContent = num1.format(r.kwhYear) + " kWh";
    $("bon-preis").textContent = num1.format(r.price * 100) + " ct";
    $("kosten-tag").textContent = eur.format(r.costDay);
    $("kosten-monat").textContent = eur.format(r.costMonth);
    $("kosten-jahr").textContent = eur.format(r.costYear);
    var doener = r.costYear / DOENER;
    $("doener").textContent = doener < 1 ? "Das ist weniger als ein Döner im Jahr."
      : "Das sind rund " + num0.format(doener) + " Döner im Jahr.";
    var v = verdict(r.costYear);
    var img = $("verdict-img");
    img.src = img.getAttribute("data-base") + v[0] + ".webp";
    $("verdict-title").textContent = v[1];
    $("verdict-text").textContent = v[2];
  }

  function renderList() {
    var box = $("liste");
    var body = $("liste-body");
    body.innerHTML = "";
    var sum = 0;
    list.forEach(function (it, i) {
      sum += it.cost;
      var row = document.createElement("div");
      row.className = "row";
      var a = document.createElement("span"); a.textContent = it.name;
      var b = document.createElement("span"); b.className = "val"; b.textContent = eur.format(it.cost);
      var del = document.createElement("button");
      del.type = "button"; del.textContent = "entfernen";
      del.setAttribute("aria-label", it.name + " entfernen");
      del.addEventListener("click", function () { list.splice(i, 1); renderList(); });
      b.appendChild(del);
      row.appendChild(a); row.appendChild(b);
      body.appendChild(row);
    });
    $("liste-summe").textContent = eur.format(sum);
    box.hidden = list.length === 0;
  }

  sel.addEventListener("change", function () { applyPreset(sel.value); });
  [w, h, m, d, p].forEach(function (el) { el.addEventListener("input", calc); });
  $("hinzufuegen").addEventListener("click", function () {
    var r = compute();
    var pr = preset(sel.value);
    var name = pr && pr.id !== "eigen" ? pr.name : "Eigenes Gerät (" + num0.format(r.watt) + " W)";
    list.push({ name: name, cost: r.costYear });
    renderList();
  });

  var q = new URLSearchParams(location.search).get("geraet");
  applyPreset(q && preset(q) ? q : "fritteuse");
})();
