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
