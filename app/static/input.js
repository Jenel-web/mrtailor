// Input screen: paste a JD, start a run, show stepped progress, cancel, go to the review screen.
(function () {
  var form = document.getElementById("tailor-form");
  var POLL_MS = Number(form.getAttribute("data-poll-ms"));
  var jd = document.getElementById("jd");
  var role = document.getElementById("role");
  var help = document.getElementById("jd-help");
  var jdError = document.getElementById("jd-error");
  var jdErrorText = document.getElementById("jd-error-text");
  var banner = document.getElementById("banner");
  var bannerTitle = document.getElementById("banner-title");
  var bannerHelp = document.getElementById("banner-help");
  var progress = document.getElementById("progress");
  var steps = Array.prototype.slice.call(document.querySelectorAll("#steps li"));
  var submit = document.getElementById("submit");
  var cancel = document.getElementById("cancel");
  var shortcut = document.getElementById("shortcut");
  var runId = null;
  var timer = null;

  var isMac = /Mac|iPhone|iPad/.test(navigator.platform || "");
  shortcut.textContent = isMac ? "⌘+Enter" : "Ctrl+Enter";

  function updateHelp() {
    var n = jd.value.length;
    help.textContent = n ? n.toLocaleString() + " characters" : help.getAttribute("data-empty");
  }

  function showBanner(title, helpText, kind) {
    banner.className = "banner" + (kind === "warn" ? " warn" : "");
    banner.querySelector(".ic").textContent = kind === "warn" ? "⚠" : "⊘";
    bannerTitle.textContent = title;
    bannerHelp.textContent = helpText;
    banner.hidden = false;
    banner.setAttribute("tabindex", "-1");
    banner.focus();
  }

  function clearMessages() {
    banner.hidden = true;
    jdError.hidden = true;
    jd.removeAttribute("aria-invalid");
  }

  function fieldError(text) {
    jdErrorText.textContent = text;
    jdError.hidden = false;
    jd.setAttribute("aria-invalid", "true");
    jd.focus();
  }

  function setRunning(on) {
    jd.disabled = on;
    role.disabled = on;
    progress.hidden = !on;
    submit.hidden = on;
    cancel.hidden = !on;
    cancel.disabled = false;
    cancel.textContent = "Cancel";
    if (!on) {
      steps.forEach(function (li) { paint(li, "todo"); });
    }
  }

  var MARKS = { done: "✔", now: "◐", todo: "○" };
  var TEXT = { done: "done", now: "in progress", todo: "" };
  function paint(li, state) {
    li.className = state;
    li.querySelector(".mark").textContent = MARKS[state];
    li.querySelector(".state-text").textContent = TEXT[state];
  }

  // The server has 5 steps; the last two ("Rendering PDF", "Writing summary") show as one.
  function renderSteps(serverSteps) {
    var ui = [serverSteps[0], serverSteps[1], serverSteps[2], null];
    var tail = serverSteps.slice(3).map(function (s) { return s.state; });
    var tailState = tail.indexOf("now") >= 0 ? "now"
      : tail.every(function (s) { return s === "done"; }) ? "done" : "todo";
    steps.forEach(function (li, i) {
      paint(li, i < 3 ? ui[i].state : tailState);
    });
  }

  function finish() {
    clearTimeout(timer);
    timer = null;
    runId = null;
    setRunning(false);
  }

  function poll() {
    fetch("/runs/" + runId + "/progress")
      .then(function (r) {
        if (!r.ok) throw new Error("progress " + r.status);
        return r.json();
      })
      .then(function (p) {
        renderSteps(p.steps);
        if (p.status === "done") {
          window.location.href = "/review/" + p.run_id;
        } else if (p.status === "error") {
          var msg = (p.error && p.error.message) || "The run failed.";
          finish();
          var help = (p.error && p.error.what_to_do) || "Check the message above and try again.";
          showBanner(msg, "Your job description is still here. " + help);
        } else if (p.status === "cancelled") {
          finish();
          showBanner("Run cancelled.", "Your job description is still here.", "warn");
        } else {
          timer = setTimeout(poll, POLL_MS);
        }
      })
      .catch(function () {
        finish();
        showBanner("Lost contact with the app.", "Your job description is still here. Check that Mr. Tailor is still running and try again.");
      });
  }

  function start() {
    clearMessages();
    if (!jd.value.trim()) {
      fieldError("The job description is empty. Paste the text of the posting.");
      return;
    }
    setRunning(true);
    renderSteps([{ state: "now" }, { state: "todo" }, { state: "todo" }, { state: "todo" }, { state: "todo" }]);
    fetch("/runs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ jd_text: jd.value, target: role.value })
    })
      .then(function (r) {
        return r.json().then(function (body) { return { ok: r.ok, body: body }; });
      })
      .then(function (res) {
        if (!res.ok) {
          setRunning(false);
          var detail = typeof res.body.detail === "string" ? res.body.detail : "The request was not accepted.";
          var todo = typeof res.body.what_to_do === "string" ? res.body.what_to_do : "Fix the problem and try again.";
          showBanner(detail, "Your job description is still here. " + todo);
          return;
        }
        runId = res.body.run_id;
        poll();
      })
      .catch(function () {
        setRunning(false);
        showBanner("Could not reach the app.", "Your job description is still here. Check that Mr. Tailor is running and try again.");
      });
  }

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    if (!runId && !jd.disabled) start();
  });

  jd.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      if (!runId && !jd.disabled) start();
    }
  });
  role.addEventListener("keydown", function (e) {
    if (e.key === "Enter") {
      e.preventDefault();
      if (!runId && !role.disabled) start();
    }
  });

  jd.addEventListener("input", function () {
    updateHelp();
    if (!jdError.hidden) clearMessages();
  });

  cancel.addEventListener("click", function () {
    if (!runId) return;
    cancel.disabled = true;
    cancel.textContent = "Cancelling…";
    fetch("/runs/" + runId + "/cancel", { method: "POST" }).catch(function () {});
  });

  updateHelp();
})();
