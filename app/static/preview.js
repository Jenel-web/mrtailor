// Review screen (T17): the PDF preview. The PDF is fetched as bytes (so the "stale" header can be
// read) and shown in an iframe from a blob URL. The last good PDF stays on screen under a
// "Rendering…" overlay until the new one is ready. One request at a time; requests that arrive
// while one is running are folded into a single follow-up.
(function () {
  var stage = document.getElementById("preview-stage");
  var frame = document.getElementById("preview-frame");
  if (!stage || !frame) return;

  var src = stage.dataset.src;
  var overlay = document.getElementById("rendering");
  var errBox = document.getElementById("preview-error");
  var zoom = "page-fit";
  var current = null;      // object URL of the PDF on screen
  var running = false, again = false;
  var MAX_STALE_RETRIES = 3;

  function show(url) {
    frame.src = url + "#zoom=" + zoom + "&toolbar=0&navpanes=0";
    if (current && current !== url) URL.revokeObjectURL(current);
    current = url;
  }

  function fetchPdf(attempt) {
    return fetch(src, { cache: "no-store" }).then(function (r) {
      if (!r.ok) throw new Error("The preview could not be made (" + r.status + ").");
      var stale = r.headers.get("X-Preview-Stale") === "1";
      return r.blob().then(function (b) {
        if (stale && attempt < MAX_STALE_RETRIES) return fetchPdf(attempt + 1);
        return b;
      });
    });
  }

  function load() {
    running = true; again = false;
    overlay.hidden = false;
    errBox.hidden = true;
    return fetchPdf(0)
      .then(function (blob) { show(URL.createObjectURL(blob)); })
      .catch(function (e) {
        errBox.textContent = e.message + " The last good preview is still shown.";
        errBox.hidden = false;
      })
      .then(function () {
        running = false;
        if (again) return load();
        overlay.hidden = true;
      });
  }

  window.mtPreview = {
    request: function () { if (running) again = true; else load(); },
  };

  document.querySelectorAll("#zoom button").forEach(function (btn) {
    btn.addEventListener("click", function () {
      zoom = btn.dataset.zoom;
      document.querySelectorAll("#zoom button").forEach(function (b) {
        b.setAttribute("aria-pressed", String(b === btn));
      });
      if (current) show(current);
    });
  });

  window.mtPreview.request();
})();
