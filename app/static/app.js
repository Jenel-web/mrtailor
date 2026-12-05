// Draggable divider between the two panes. Mouse/touch drag and arrow keys (when focused).
(function () {
  var MIN = 30, MAX = 70, STEP = 2;

  function setWidth(panes, divider, pct) {
    pct = Math.max(MIN, Math.min(MAX, pct));
    panes.style.setProperty("--left-width", pct + "%");
    divider.setAttribute("aria-valuenow", String(Math.round(pct)));
  }

  function init(divider) {
    var panes = divider.parentElement;
    divider.addEventListener("pointerdown", function (e) {
      divider.setPointerCapture(e.pointerId);
      divider.classList.add("dragging");
    });
    divider.addEventListener("pointermove", function (e) {
      if (!divider.classList.contains("dragging")) return;
      var box = panes.getBoundingClientRect();
      setWidth(panes, divider, ((e.clientX - box.left) / box.width) * 100);
    });
    function stop() { divider.classList.remove("dragging"); }
    divider.addEventListener("pointerup", stop);
    divider.addEventListener("pointercancel", stop);
    divider.addEventListener("keydown", function (e) {
      var now = Number(divider.getAttribute("aria-valuenow")) || 55;
      if (e.key === "ArrowLeft") { setWidth(panes, divider, now - STEP); e.preventDefault(); }
      if (e.key === "ArrowRight") { setWidth(panes, divider, now + STEP); e.preventDefault(); }
    });
  }

  document.querySelectorAll(".divider").forEach(init);
})();

// Review screen (T15): filter, source fact and diff toggles. Read-only.
(function () {
  var list = document.getElementById("bullet-list");
  if (!list) return;

  function applyFilter(mode) {
    var shown = 0;
    list.querySelectorAll("[data-bullet]").forEach(function (row) {
      var ok = mode === "all" ||
        (mode === "flagged" && row.dataset.flagged === "true") ||
        (mode === "unreviewed" && row.dataset.reviewed === "false");
      row.hidden = !ok;
      if (ok) shown++;
    });
    // hide an entry heading when none of its bullets show
    list.querySelectorAll("[data-group]").forEach(function (g) {
      var n = g.nextElementSibling, any = false;
      while (n && !n.hasAttribute("data-group")) {
        if (n.hasAttribute("data-bullet") && !n.hidden) any = true;
        n = n.nextElementSibling;
      }
      g.hidden = !any;
    });
    document.getElementById("filter-empty").hidden = shown > 0;
  }

  document.querySelectorAll("#filter button").forEach(function (btn) {
    btn.addEventListener("click", function () {
      document.querySelectorAll("#filter button").forEach(function (b) {
        b.setAttribute("aria-pressed", String(b === btn));
      });
      applyFilter(btn.dataset.filter);
    });
  });

  list.addEventListener("click", function (e) {
    var t = e.target.closest("[data-toggle]");
    if (!t) return;
    var target = document.getElementById(t.dataset.toggle);
    target.hidden = !target.hidden;
    var open = String(!target.hidden);
    if (t.hasAttribute("aria-pressed")) t.setAttribute("aria-pressed", open);
    if (t.hasAttribute("aria-expanded")) t.setAttribute("aria-expanded", open);
  });
})();
