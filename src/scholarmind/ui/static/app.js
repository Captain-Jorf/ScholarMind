(function () {
  "use strict";

  // ── Dashboard: launch paper-process ─────────────────────
  document.querySelectorAll("[data-launch-process]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var paperId = btn.getAttribute("data-paper-id");
      if (!paperId) return;

      btn.disabled = true;
      btn.textContent = "Launching...";

      fetch("/workflows/process/" + encodeURIComponent(paperId), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
      })
        .then(function (res) {
          if (!res.ok) throw new Error("HTTP " + res.status);
          return res.json();
        })
        .then(function (job) {
          window.location.href = "/ui/workflows/" + job.job_id;
        })
        .catch(function (err) {
          alert("Failed to launch workflow: " + err.message);
          btn.disabled = false;
          btn.textContent = "Run paper-process";
        });
    });
  });

  // ── Workflow detail: live progress ──────────────────────
  var runtime = document.getElementById("sm-job-runtime");
  if (!runtime) return;

  var eventsUrl = runtime.getAttribute("data-events-url");
  var pollUrl = runtime.getAttribute("data-poll-url");

  var statusEl = document.getElementById("sm-job-status");
  var stepEl = document.getElementById("sm-job-current-step");
  var barEl = document.getElementById("sm-job-progress-bar");
  var labelEl = document.getElementById("sm-job-progress-label");
  var logEl = document.getElementById("sm-step-log");

  function applyBadge(el, statusValue) {
    if (!el) return;
    el.className = "sm-badge sm-badge-" + statusValue;
    el.textContent = statusValue;
  }

  function appendStep(step, status, message) {
    if (!logEl) return;
    var li = document.createElement("li");
    li.className = "sm-step-item sm-step-" + status;

    var nameSpan = document.createElement("span");
    nameSpan.className = "sm-step-name";
    nameSpan.textContent = step;

    var badge = document.createElement("span");
    badge.className = "sm-badge sm-badge-" + status;
    badge.textContent = status;

    var msg = document.createElement("span");
    msg.className = "sm-step-msg";
    msg.textContent = message || "";

    li.appendChild(nameSpan);
    li.appendChild(badge);
    li.appendChild(msg);
    logEl.appendChild(li);
  }

  function finalizeAndReload() {
    // Full reload once job is done, so server-rendered result block appears.
    setTimeout(function () { window.location.reload(); }, 400);
  }

  function startPolling() {
    var timer = setInterval(function () {
      fetch(pollUrl)
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (job) {
          if (!job) return;
          applyBadge(statusEl, job.status);
          if (stepEl) {
            stepEl.textContent = job.current_step || "—";
          }
          if (barEl) barEl.style.width = job.progress_percent + "%";
          if (labelEl) labelEl.textContent = job.progress_percent + "%";
          if (job.status === "completed" || job.status === "failed") {
            clearInterval(timer);
            finalizeAndReload();
          }
        })
        .catch(function () { /* keep polling */ });
    }, 1000);
  }

  if (typeof EventSource === "undefined") {
    startPolling();
    return;
  }

  var es;
  try {
    es = new EventSource(eventsUrl);
  } catch (e) {
    startPolling();
    return;
  }

  es.addEventListener("step", function (evt) {
    try {
      var data = JSON.parse(evt.data);
      appendStep(data.step, data.status, data.message);
      if (stepEl) stepEl.textContent = data.step;
    } catch (e) { /* ignore */ }
  });

  es.addEventListener("done", function (evt) {
    try {
      var data = JSON.parse(evt.data);
      if (data.status) applyBadge(statusEl, data.status);
      if (typeof data.progress_percent === "number") {
        if (barEl) barEl.style.width = data.progress_percent + "%";
        if (labelEl) labelEl.textContent = data.progress_percent + "%";
      }
    } catch (e) { /* ignore */ }
    es.close();
    finalizeAndReload();
  });

  es.onerror = function () {
    es.close();
    startPolling();
  };
})();
