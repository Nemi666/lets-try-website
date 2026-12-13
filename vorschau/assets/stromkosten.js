// Stromkosten-Rechner – rechnet komplett im Browser, speichert nichts.
(function () {
  "use strict";

  // Richtwerte kommen aus stromkosten-daten.js (wird von build.py erzeugt).
  var PRESETS = window.STROM_PRESETS || [];

  var DOENER = 8; // € pro Döner, für den Vergleich
  var WEEKS = 365 / 7;

  var $ = function (id) { return document.getElementById(id); };
  var eur = new Intl.NumberFormat("de-DE", { style: "currency", currency: "EUR" });
  var num1 = new Intl.NumberFormat("de-DE", { maximumFractionDigits: 1 });
  var num0 = new Intl.NumberFormat("de-DE", { maximumFractionDigits: 0 });

  var sel = $("geraet"), w = $("watt"), h = $("stunden"), m = $("minuten"),
      d = $("tage"), p = $("preis");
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

  function applyPreset(id) {
    var pr = PRESETS.filter(function (x) { return x.id === id; })[0] || PRESETS[0];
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
    var price = val(p, 37) / 100; // €/kWh
    var kwhDay = watt * hours / 1000;
    var kwhYear = kwhDay * days * WEEKS;
    var costYear = kwhYear * price;
    return { watt: watt, hours: hours, days: days, kwhYear: kwhYear, costYear: costYear,
             costMonth: costYear / 12, costDay: costYear / 365 };
  }

  function verdict(cost) {
    if (cost < 10) return ["zookie-lacht-traenen", "Peanuts!", "Darüber lacht Zookie nur. Hier lohnt sich Sparen kaum."];
    if (cost < 40) return ["zookie-neutral", "Geht klar.", "Kein großer Brocken, aber auch nicht nichts."];
    if (cost < 120) return ["zookie-skeptisch", "Das läppert sich.", "Hier kann sich ein Blick auf Nutzung oder Gerät lohnen."];
    if (cost < 300) return ["zookie-arme-verschraenkt", "Zookie ist nicht amused.", "Ein echter Kostenfaktor. Sparpotenzial prüfen!"];
    return ["zookie-geschockt", "Autsch!", "Das ist richtig viel Geld im Jahr. Hier steckt das größte Sparpotenzial."];
  }

  function calc() {
    var r = compute();
    $("kosten-jahr").textContent = eur.format(r.costYear);
    $("kosten-monat").textContent = eur.format(r.costMonth);
    $("kosten-tag").textContent = eur.format(r.costDay);
    $("kwh-jahr").textContent = num1.format(r.kwhYear) + " kWh";
    var doener = r.costYear / DOENER;
    $("doener").textContent = doener < 1
      ? "weniger als einen Döner"
      : "rund " + num0.format(doener) + " Döner";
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
      var tr = document.createElement("tr");
      var td1 = document.createElement("td"); td1.textContent = it.name;
      var td2 = document.createElement("td"); td2.className = "num"; td2.textContent = eur.format(it.cost);
      var td3 = document.createElement("td"); td3.className = "num";
      var b = document.createElement("button");
      b.className = "del"; b.type = "button"; b.textContent = "✕";
      b.setAttribute("aria-label", it.name + " entfernen");
      b.addEventListener("click", function () { list.splice(i, 1); renderList(); });
      td3.appendChild(b);
      tr.appendChild(td1); tr.appendChild(td2); tr.appendChild(td3);
      body.appendChild(tr);
    });
    $("liste-summe").textContent = eur.format(sum);
    box.hidden = list.length === 0;
  }

  sel.addEventListener("change", function () { applyPreset(sel.value); });
  [w, h, m, d, p].forEach(function (el) { el.addEventListener("input", calc); });
  $("hinzufuegen").addEventListener("click", function () {
    var r = compute();
    var pr = PRESETS.filter(function (x) { return x.id === sel.value; })[0];
    var name = pr && pr.id !== "eigen" ? pr.name : "Eigenes Gerät (" + num0.format(r.watt) + " W)";
    list.push({ name: name, cost: r.costYear });
    renderList();
  });

  applyPreset("fritteuse");
  sel.value = "fritteuse";
})();
