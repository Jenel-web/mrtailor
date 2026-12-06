// Review screen (T16): bullet actions, inline edit, swap picker, undo, toast and keyboard.
// The server stays the only place that decides anything. This file calls the local endpoints and
// then re-reads the server-rendered page (GET /review/<run>) to update rows, counts and flags.
(function () {
  var panes = document.getElementById("panes");
  var pane = document.getElementById("bullet-pane");
  var list = document.getElementById("bullet-list");
  if (!panes || !list) return;

  var run = panes.dataset.run;
  var undoBtn = document.getElementById("undo-btn");
  var region = document.getElementById("toast-region");
  var keysBox = document.getElementById("keys-enabled");
  var SETTING = "mrTailor.singleKeyShortcuts";
  var busy = false;

  // ---- setting: single-key shortcuts on/off (this browser only) ------------------------------
  function keysOn() { return keysBox.checked; }
  try { if (localStorage.getItem(SETTING) === "off") keysBox.checked = false; } catch (e) { /* ignore */ }
  keysBox.addEventListener("change", function () {
    try { localStorage.setItem(SETTING, keysBox.checked ? "on" : "off"); } catch (e) { /* ignore */ }
  });

  // ---- helpers -------------------------------------------------------------------------------
  function rows() { return Array.prototype.slice.call(list.querySelectorAll("[data-bullet]")); }
  function visibleRows() { return rows().filter(function (r) { return !r.hidden; }); }
  function rowOf(el) { return el && el.closest ? el.closest("[data-bullet]") : null; }
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text;
    return n;
  }
  function snippet(text) { return text.length > 48 ? text.slice(0, 45) + "…" : text; }

  // ---- toast ---------------------------------------------------------------------------------
  function toast(message, opts) {
    opts = opts || {};
    region.textContent = "";
    var t = el("div", "toast" + (opts.error ? " error" : ""));
    if (opts.error) t.setAttribute("role", "alert");
    var body = el("div");
    body.appendChild(el("div", "", message));
    (opts.lines || []).forEach(function (l) { body.appendChild(el("div", "caption", l)); });
    t.appendChild(body);
    if (opts.undo) {
      var u = el("button", "btn sm", "Undo");
      u.type = "button";
      u.setAttribute("data-toast-undo", "");
      u.addEventListener("click", function () { undo(); });
      t.appendChild(u);
    }
    var x = el("button", "btn sm icon", "×");
    x.type = "button";
    x.setAttribute("aria-label", "Dismiss message");
    x.addEventListener("click", function () { region.textContent = ""; });
    t.appendChild(x);
    region.appendChild(t);
  }

  // ---- re-read the server-rendered page and swap what changed --------------------------------
  function openIds() {
    return Array.prototype.map.call(list.querySelectorAll("[data-toggle]"), function (b) {
      var t = document.getElementById(b.dataset.toggle);
      return t && !t.hidden ? b.dataset.toggle : null;
    }).filter(Boolean);
  }

  function refresh(focusId, fallbackIds) {
    var open = openIds();
    return fetch("/review/" + encodeURIComponent(run), { headers: { Accept: "text/html" } })
      .then(function (r) { if (!r.ok) throw new Error("Could not reload the review (" + r.status + ")."); return r.text(); })
      .then(function (html) {
        var doc = new DOMParser().parseFromString(html, "text/html");
        list.innerHTML = doc.getElementById("bullet-list").innerHTML;
        document.getElementById("run-warnings").innerHTML = doc.getElementById("run-warnings").innerHTML;
        var oldSug = document.getElementById("suggestions"), newSug = doc.getElementById("suggestions");
        if (oldSug && newSug) oldSug.querySelector("summary").textContent = newSug.querySelector("summary").textContent;
        // counts: everything in the summary bar before the filter
        var bar = pane.querySelector(".summary-bar"), nbar = doc.querySelector(".summary-bar");
        var grow = bar.querySelector(".grow");
        while (bar.firstElementChild && bar.firstElementChild !== grow) bar.removeChild(bar.firstElementChild);
        Array.prototype.slice.call(nbar.children).some(function (c) {
          if (c.classList.contains("grow")) return true;
          bar.insertBefore(document.importNode(c, true), grow);
          return false;
        });
        // right pane: page count, fit meter and the screen-reader text, then a new preview
        ["page-count", "fit-slot", "resume-text"].forEach(function (id) {
          var o = document.getElementById(id), n = doc.getElementById(id);
          if (o && n) o.innerHTML = n.innerHTML;
        });
        if (window.mtPreview) window.mtPreview.request();
        var exp = document.getElementById("export-btn"), nexp = doc.getElementById("export-btn");
        exp.disabled = nexp.disabled;
        exp.setAttribute("aria-disabled", String(nexp.disabled));
        if (nexp.title) exp.title = nexp.title; else exp.removeAttribute("title");
        undoBtn.disabled = doc.getElementById("undo-btn").disabled;
        undoBtn.setAttribute("aria-disabled", String(undoBtn.disabled));
        // keep open source/diff panels open
        open.forEach(function (id) {
          var t = document.getElementById(id), b = list.querySelector('[data-toggle="' + id + '"]');
          if (t && b) {
            t.hidden = false;
            if (b.hasAttribute("aria-pressed")) b.setAttribute("aria-pressed", "true");
            if (b.hasAttribute("aria-expanded")) b.setAttribute("aria-expanded", "true");
          }
        });
        // re-apply the active filter (the T15 handler does the work)
        var active = document.querySelector('#filter button[aria-pressed="true"]');
        if (active) active.click();
        var target = null;
        [focusId].concat(fallbackIds || []).some(function (id) {
          var r = id && document.getElementById("b-" + id);
          if (r && !r.hidden) { target = r; return true; }
          return false;
        });
        if (!target) target = visibleRows()[0];
        if (target) target.focus();
        else pane.focus();
      });
  }

  // ---- calls ---------------------------------------------------------------------------------
  function post(path, body) {
    return fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body || {}),
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) {
        if (!r.ok) { var e = new Error(typeof j.detail === "string" ? j.detail : "Request failed (" + r.status + ")."); e.status = r.status; throw e; }
        return j;
      });
    });
  }

  function neighbours(row) {
    var v = visibleRows(), i = v.indexOf(row), out = [];
    if (v[i + 1]) out.push(v[i + 1].dataset.bullet);
    if (v[i - 1]) out.push(v[i - 1].dataset.bullet);
    return out;
  }

  var VERB = { accept: "Accepted", edit: "Edited", swap: "Swapped", remove: "Removed" };

  function act(row, action, body) {
    if (busy) return null;
    busy = true;
    var id = row.dataset.bullet, before = snippet(row.querySelector(".bullet-text").textContent);
    var near = neighbours(row);
    row.setAttribute("aria-busy", "true");
    return post("/runs/" + encodeURIComponent(run) + "/bullets/" + encodeURIComponent(id) + "/" + action, body)
      .then(function (j) {
        return refresh(id, near).then(function () {
          toast(VERB[action] + ": " + before, { undo: true, lines: (j.result && j.result.messages) || [] });
        });
      })
      .catch(function (e) { row.removeAttribute("aria-busy"); throw e; });
  }

  function guarded(p, row) {
    if (!p) return Promise.resolve();
    return p.catch(function (e) {
      if (row) row.removeAttribute("aria-busy");
      toast(e.message, { error: true });
      throw e;
    }).then(function () { busy = false; }, function (e) { busy = false; return e; });
  }

  function undo() {
    if (busy || undoBtn.disabled) return;
    busy = true;
    var focused = rowOf(document.activeElement);
    post("/runs/" + encodeURIComponent(run) + "/undo")
      .then(function (j) {
        var id = (j.result && j.result.bullet_id) || (focused && focused.dataset.bullet);
        return refresh(id, []).then(function () {
          toast(j.result ? "Undid the last change." : "Nothing to undo.", { lines: (j.result && j.result.messages) || [] });
        });
      })
      .catch(function (e) { toast(e.message, { error: true }); })
      .then(function () { busy = false; });
  }

  // ---- inline edit ---------------------------------------------------------------------------
  function closePanels(row) {
    row.querySelectorAll("[data-editor],[data-picker]").forEach(function (p) { p.hidden = true; p.textContent = ""; });
  }

  function openEdit(row) {
    closePanels(row);
    var box = row.querySelector("[data-editor]");
    var ta = el("textarea", "field-control");
    ta.value = row.querySelector(".bullet-text").textContent;
    ta.setAttribute("aria-label", "Edit bullet text");
    var err = el("div", "field-error");
    err.hidden = true;
    var save = el("button", "btn sm primary", "Save"); save.type = "button";
    var cancel = el("button", "btn sm", "Cancel"); cancel.type = "button";
    var bar = el("div", "actions"); bar.appendChild(save); bar.appendChild(cancel);
    box.appendChild(ta); box.appendChild(err); box.appendChild(bar);
    box.hidden = false;
    ta.focus();

    function close() { closePanels(row); row.focus(); }
    function submit() {
      if (!ta.value.trim()) { err.textContent = "The bullet cannot be empty."; err.hidden = false; ta.setAttribute("aria-invalid", "true"); return; }
      guarded(act(row, "edit", { text: ta.value }), row).then(function (e) {
        if (e instanceof Error && document.body.contains(box)) { err.textContent = e.message; err.hidden = false; ta.setAttribute("aria-invalid", "true"); ta.focus(); }
      });
    }
    save.addEventListener("click", submit);
    cancel.addEventListener("click", close);
    ta.addEventListener("keydown", function (e) {
      if (e.key === "Escape") { e.preventDefault(); close(); }
      else if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); submit(); }
    });
  }

  // ---- swap picker ---------------------------------------------------------------------------
  function openSwap(row) {
    closePanels(row);
    var box = row.querySelector("[data-picker]");
    box.hidden = false;
    box.appendChild(el("div", "caption muted", "Loading alternatives…"));
    fetch("/runs/" + encodeURIComponent(run) + "/bullets/" + encodeURIComponent(row.dataset.bullet) + "/alternatives")
      .then(function (r) { return r.json().then(function (j) { if (!r.ok) throw new Error(j.detail || "Could not load alternatives."); return j; }); })
      .then(function (j) {
        box.textContent = "";
        var alts = j.alternatives || [];
        box.appendChild(el("div", "lbl caption muted", alts.length ? "Swap for one of these (from your profile)" : "No other bullets in your profile for this entry."));
        alts.forEach(function (a) {
          var b = el("button", "alt"); b.type = "button";
          b.appendChild(el("span", "", a.text));
          var meta = el("span", "caption muted", (a.source === "profile" ? "From your profile, not yet rewritten" : "Rewritten earlier") +
            (a.flags && a.flags.length ? " · " + a.flags.map(function (f) { return f.code; }).join(", ") : ""));
          b.appendChild(meta);
          b.addEventListener("click", function () {
            guarded(act(row, "swap", { alternative_id: a.id }), row);
          });
          box.appendChild(b);
        });
        var cancel = el("button", "btn sm", "Cancel"); cancel.type = "button";
        cancel.addEventListener("click", function () { closePanels(row); row.focus(); });
        box.appendChild(cancel);
        (box.querySelector(".alt") || cancel).focus();
        box.addEventListener("keydown", function (e) { if (e.key === "Escape") { closePanels(row); row.focus(); } });
      })
      .catch(function (e) { box.textContent = ""; box.appendChild(el("div", "field-error", e.message)); });
  }

  // ---- row actions ---------------------------------------------------------------------------
  function run_(row, action) {
    if (!row || busy) return;
    if (action === "edit") return openEdit(row);
    if (action === "swap") return openSwap(row);
    guarded(act(row, action), row);
  }

  list.addEventListener("click", function (e) {
    var b = e.target.closest("[data-act]");
    if (b) run_(rowOf(b), b.dataset.act);
  });
  undoBtn.addEventListener("click", undo);

  // ---- keyboard ------------------------------------------------------------------------------
  function typing(t) { return t && /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName); }

  pane.addEventListener("keydown", function (e) {
    if (e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey || typing(e.target) || !keysOn()) return;
    if (e.target !== pane && !list.contains(e.target)) return; // only when the bullet list has focus
    var key = e.key.toLowerCase(), row = rowOf(e.target), v = visibleRows();
    if (key === "j" || key === "k") {
      if (!v.length) return;
      var i = row ? v.indexOf(row) : -1;
      var next = key === "j" ? v[Math.min(i + 1, v.length - 1)] : v[i < 0 ? 0 : Math.max(i - 1, 0)];
      next.focus();
      e.preventDefault();
      return;
    }
    if (!row) return;
    var map = { a: "accept", e: "edit", s: "swap", r: "remove" };
    if (map[key]) { e.preventDefault(); run_(row, map[key]); }
    else if (key === "d") {
      var d = row.querySelector('[data-toggle^="diff-"]');
      if (d) { e.preventDefault(); d.click(); }
    }
  });

  document.addEventListener("keydown", function (e) {
    if ((e.ctrlKey || e.metaKey) && !e.shiftKey && !e.altKey && e.key.toLowerCase() === "z") {
      if (typing(e.target)) return; // the text box keeps its own undo
      var dlg = document.getElementById("export-dialog");
      if (dlg && !dlg.hidden) return; // nothing changes behind an open dialog
      e.preventDefault();
      undo();
    }
  });

  // ---- export (T18) --------------------------------------------------------------------------
  // The server decides everything: what needs confirming, the file name, and whether it is refused.
  var exportBtn = document.getElementById("export-btn");
  var dialog = document.getElementById("export-dialog");
  var dItems = document.getElementById("export-items");
  var dSub = document.getElementById("export-sub");
  var dError = document.getElementById("export-error");
  var dBack = document.getElementById("export-back");
  var dGo = document.getElementById("export-anyway");
  var inertEls = [document.querySelector(".topbar"), panes, document.querySelector(".hints")];

  function postExport(confirm) {
    return fetch("/runs/" + encodeURIComponent(run) + "/export", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ confirm: confirm }),
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) {
        if (r.ok || (j && j.status)) return j; // 409 "refused" is a normal result object
        throw new Error(typeof j.detail === "string" ? j.detail : "Export failed (" + r.status + ").");
      });
    });
  }

  function openDialog(check) {
    dItems.textContent = "";
    check.items.forEach(function (it) {
      var li = el("li");
      var danger = it.kind === "danger_flag";
      var label = it.kind === "unconfirmed_number" ? "Unconfirmed number" : it.kind === "placeholder" ? "Placeholder" : (it.code || "Needs review");
      var c = el("span", "chip " + (danger ? "danger" : "warning"));
      c.appendChild(el("span", "", danger ? "⊘" : "⚠")).setAttribute("aria-hidden", "true");
      c.appendChild(document.createTextNode(" " + label));
      li.appendChild(c);
      li.appendChild(document.createTextNode(" " + it.text));
      li.appendChild(el("div", "caption muted", it.message));
      dItems.appendChild(li);
    });
    dSub.textContent = "These items are still unresolved. The file will be saved as " + check.file_name + (check.draft ? " (a draft: it has an unconfirmed number or placeholder)." : ".");
    dError.hidden = true;
    dialog.hidden = false;
    inertEls.forEach(function (n) { if (n) n.setAttribute("inert", ""); });
    dBack.focus();
  }

  function closeDialog() {
    dialog.hidden = true;
    inertEls.forEach(function (n) { if (n) n.removeAttribute("inert"); });
    exportBtn.focus();
  }

  function exported(res) {
    toast("Exported " + res.file_name, { lines: res.path ? ["Saved to " + res.path] : [] });
  }

  function doExport(confirm) {
    if (busy) return;
    busy = true;
    exportBtn.setAttribute("aria-busy", "true");
    postExport(confirm)
      .then(function (res) {
        if (res.status === "exported") { if (!dialog.hidden) closeDialog(); exported(res); }
        else if (res.status === "needs_confirmation") { openDialog(res.check); }
        else { // refused: the page overflows
          var msg = res.message || "The page overflows, so it cannot be exported.";
          if (!dialog.hidden) { dError.textContent = msg; dError.hidden = false; }
          else toast(msg, { error: true });
        }
      })
      .catch(function (e) {
        if (!dialog.hidden) { dError.textContent = e.message; dError.hidden = false; }
        else toast(e.message, { error: true });
      })
      .then(function () { busy = false; exportBtn.removeAttribute("aria-busy"); });
  }

  exportBtn.addEventListener("click", function () { doExport(false); });
  dBack.addEventListener("click", closeDialog);
  dGo.addEventListener("click", function () { doExport(true); });
  dialog.addEventListener("keydown", function (e) {
    if (e.key === "Escape") { e.preventDefault(); closeDialog(); return; }
    if (e.key !== "Tab") return;
    var f = [dBack, dGo]; // the only controls in the dialog: keep Tab inside it
    var i = f.indexOf(document.activeElement);
    e.preventDefault();
    f[(i + (e.shiftKey ? f.length - 1 : 1)) % f.length].focus();
  });
})();
