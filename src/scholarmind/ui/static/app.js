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

  // ── Search tab ──────────────────────────────────────────
  (function initSearchTab() {
    var form = document.getElementById("sm-search-form");
    if (!form) return;

    var queryEl   = document.getElementById("sm-search-query");
    var limitEl   = document.getElementById("sm-search-limit");
    var submitEl  = document.getElementById("sm-search-submit");
    var statusEl  = document.getElementById("sm-search-status");
    var resSection    = document.getElementById("sm-search-results-section");
    var emptySection  = document.getElementById("sm-search-empty-section");
    var summaryEl     = document.getElementById("sm-search-summary");
    var tbody     = document.getElementById("sm-search-results-body");

    function collectSources() {
      var boxes = form.querySelectorAll("input[name='sources']:checked");
      var arr = [];
      boxes.forEach(function (b) { arr.push(b.value); });
      return arr;
    }

    function textCell(value) {
      var td = document.createElement("td");
      td.textContent = value == null ? "" : String(value);
      return td;
    }

    function authorsCell(list) {
      var td = document.createElement("td");
      if (Array.isArray(list) && list.length > 0) {
        var shown = list.slice(0, 3).join(", ");
        if (list.length > 3) shown += " et al.";
        td.textContent = shown;
      } else {
        td.textContent = "";
      }
      return td;
    }

    function sourceCell(value) {
      var td = document.createElement("td");
      var span = document.createElement("span");
      span.className = "sm-badge sm-badge-source";
      span.textContent = value || "unknown";
      td.appendChild(span);
      return td;
    }

    function actionCell(paperId, hasPdf) {
      var td = document.createElement("td");
      var btn = document.createElement("button");
      btn.className = "sm-btn sm-btn-secondary";
      btn.textContent = hasPdf ? "Download" : "No PDF";
      btn.disabled = !hasPdf;
      btn.setAttribute("data-search-download", "1");
      btn.setAttribute("data-paper-id", paperId);
      td.appendChild(btn);
      return td;
    }

    function renderResults(data) {
      tbody.innerHTML = "";
      var papers = (data && data.papers) || [];

      if (papers.length === 0) {
        resSection.hidden = true;
        emptySection.hidden = false;
        summaryEl.textContent = "";
        return;
      }

      emptySection.hidden = true;
      resSection.hidden = false;
      summaryEl.textContent =
        papers.length + " deduplicated result" + (papers.length === 1 ? "" : "s") +
        " (from " + (data.total || 0) + " raw)";

      papers.forEach(function (p) {
        var tr = document.createElement("tr");
        tr.appendChild(textCell(p.title || "(untitled)"));
        tr.appendChild(authorsCell(p.authors));
        tr.appendChild(textCell(p.year || ""));
        tr.appendChild(sourceCell(p.source));
        tr.appendChild(actionCell(p.id, Boolean(p.url_pdf)));
        tbody.appendChild(tr);
      });
    }

    function submitSearch(ev) {
      ev.preventDefault();
      var query = (queryEl.value || "").trim();
      if (!query) return;

      var sources = collectSources();
      if (sources.length === 0) {
        statusEl.textContent = "Select at least one source.";
        return;
      }

      var payload = {
        query: query,
        limit: parseInt(limitEl.value || "10", 10),
        sources: sources,
      };

      submitEl.disabled = true;
      statusEl.textContent = "Searching...";

      fetch("/discovery/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      })
        .then(function (res) {
          if (!res.ok) return res.json().then(function (j) {
            throw new Error(j.detail || ("HTTP " + res.status));
          });
          return res.json();
        })
        .then(function (data) {
          statusEl.textContent = "";
          renderResults(data);
        })
        .catch(function (err) {
          statusEl.textContent = "Search failed: " + err.message;
        })
        .finally(function () {
          submitEl.disabled = false;
        });
    }

    form.addEventListener("submit", submitSearch);

    document.addEventListener("click", function (ev) {
      var target = ev.target;
      if (!(target instanceof HTMLElement)) return;
      if (target.getAttribute("data-search-download") !== "1") return;

      var paperId = target.getAttribute("data-paper-id");
      if (!paperId) return;

      target.disabled = true;
      target.textContent = "Downloading...";

      fetch("/discovery/download", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ paper_id: paperId }),
      })
        .then(function (res) {
          if (!res.ok) return res.json().then(function (j) {
            throw new Error(j.detail || ("HTTP " + res.status));
          });
          return res.json();
        })
        .then(function (info) {
          if (info.status === "downloaded") {
            target.textContent = "Downloaded";
          } else {
            target.textContent = "Failed";
            target.disabled = false;
          }
        })
        .catch(function (err) {
          target.textContent = "Failed";
          target.disabled = false;
          alert("Download failed: " + err.message);
        });
    });
  })();

  // ── Upload tab ──────────────────────────────────────────
  (function initUploadTab() {
    var form = document.getElementById("sm-upload-form");
    if (!form) return;

    var dropzone  = document.getElementById("sm-dropzone");
    var fileInput = document.getElementById("sm-upload-file");
    var nameEl    = document.getElementById("sm-dropzone-filename");
    var submitEl  = document.getElementById("sm-upload-submit");
    var statusEl  = document.getElementById("sm-upload-status");
    var autoEl    = document.getElementById("sm-upload-autostart");
    var progWrap  = document.getElementById("sm-upload-progress-wrap");
    var progBar   = document.getElementById("sm-upload-progress-bar");

    var resSection = document.getElementById("sm-upload-result-section");
    var idEl       = document.getElementById("sm-upload-result-id");
    var titleEl    = document.getElementById("sm-upload-result-title");
    var stEl       = document.getElementById("sm-upload-result-status");
    var runNowBtn  = document.getElementById("sm-upload-run-now");

    function setFile(file) {
      if (!file) {
        nameEl.textContent = "";
        submitEl.disabled = true;
        return;
      }
      nameEl.textContent = file.name + " (" + Math.round(file.size / 1024) + " KB)";
      submitEl.disabled = false;
    }

    dropzone.addEventListener("click", function () {
      fileInput.click();
    });
    dropzone.addEventListener("keydown", function (ev) {
      if (ev.key === "Enter" || ev.key === " ") {
        ev.preventDefault();
        fileInput.click();
      }
    });

    fileInput.addEventListener("change", function () {
      setFile(fileInput.files && fileInput.files[0]);
    });

    ["dragenter", "dragover"].forEach(function (evt) {
      dropzone.addEventListener(evt, function (ev) {
        ev.preventDefault();
        ev.stopPropagation();
        dropzone.classList.add("is-dragover");
      });
    });
    ["dragleave", "drop"].forEach(function (evt) {
      dropzone.addEventListener(evt, function (ev) {
        ev.preventDefault();
        ev.stopPropagation();
        dropzone.classList.remove("is-dragover");
      });
    });
    dropzone.addEventListener("drop", function (ev) {
      var dt = ev.dataTransfer;
      if (!dt || !dt.files || dt.files.length === 0) return;
      var file = dt.files[0];
      var dataList = new DataTransfer();
      dataList.items.add(file);
      fileInput.files = dataList.files;
      setFile(file);
    });

    function launchWorkflow(paperId) {
      statusEl.textContent = "Starting workflow...";
      fetch("/workflows/process/" + encodeURIComponent(paperId), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
      })
        .then(function (r) {
          if (!r.ok) return r.json().then(function (j) {
            throw new Error(j.detail || ("HTTP " + r.status));
          });
          return r.json();
        })
        .then(function (job) {
          window.location.href = "/ui/workflows/" + job.job_id;
        })
        .catch(function (err) {
          statusEl.textContent = "Workflow start failed: " + err.message;
          runNowBtn.hidden = false;
        });
    }

    runNowBtn.addEventListener("click", function () {
      var pid = runNowBtn.getAttribute("data-paper-id");
      if (pid) launchWorkflow(pid);
    });

    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var file = fileInput.files && fileInput.files[0];
      if (!file) return;

      submitEl.disabled = true;
      statusEl.textContent = "Uploading...";
      progWrap.hidden = false;
      progBar.style.width = "0%";

      var xhr = new XMLHttpRequest();
      xhr.open("POST", "/library/upload", true);

      xhr.upload.onprogress = function (e) {
        if (e.lengthComputable) {
          var pct = Math.round((e.loaded / e.total) * 100);
          progBar.style.width = pct + "%";
        }
      };

      xhr.onload = function () {
        if (xhr.status >= 200 && xhr.status < 300) {
          var paper;
          try { paper = JSON.parse(xhr.responseText); }
          catch (e) {
            statusEl.textContent = "Upload succeeded but response was invalid.";
            submitEl.disabled = false;
            return;
          }

          statusEl.textContent = "Upload complete.";
          progBar.style.width = "100%";

          idEl.textContent    = paper.id || "";
          titleEl.textContent = paper.title || "";
          stEl.textContent    = paper.status || "";
          runNowBtn.setAttribute("data-paper-id", paper.id || "");
          resSection.hidden = false;

          if (autoEl.checked && paper.id) {
            launchWorkflow(paper.id);
            submitEl.disabled = false;
          } else {
            runNowBtn.hidden = false;
            submitEl.disabled = false;
          }
        } else {
          var msg = "HTTP " + xhr.status;
          try {
            var body = JSON.parse(xhr.responseText);
            if (body.detail) msg = body.detail;
          } catch (e) { /* ignore */ }
          statusEl.textContent = "Upload failed: " + msg;
          submitEl.disabled = false;
        }
      };

      xhr.onerror = function () {
        statusEl.textContent = "Upload failed: network error.";
        submitEl.disabled = false;
      };

      var fd = new FormData();
      fd.append("file", file);
      xhr.send(fd);
    });
  })();

  // ── Library tab ─────────────────────────────────────────
  (function initLibraryTab() {
    var table = document.getElementById("sm-library-table");
    if (!table) return;

    var refreshBtn = document.getElementById("sm-library-refresh-status");

    function setFlag(row, flag, state) {
      var el = row.querySelector('[data-lib-flag="' + flag + '"]');
      if (!el) return;
      el.textContent = state;
      el.className = "sm-badge sm-badge-lib-" + state;
    }

    function setRowStatus(row, text) {
      var el = row.querySelector("[data-lib-row-status]");
      if (el) el.textContent = text || "";
    }

    function checkStatus(paperId, row) {
      fetch("/parsing/" + encodeURIComponent(paperId))
        .then(function (r) { setFlag(row, "parsed", r.ok ? "yes" : "no"); })
        .catch(function () { setFlag(row, "parsed", "no"); });

      fetch("/graph/" + encodeURIComponent(paperId))
        .then(function (r) { setFlag(row, "graphed", r.ok ? "yes" : "no"); })
        .catch(function () { setFlag(row, "graphed", "no"); });

      // Check indexed status via retrieval search with paper filter
      fetch("/retrieval/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: "test", top_k: 1, paper_ids: [paperId], mode: "dense" })
      })
        .then(function (r) {
          if (!r.ok) { setFlag(row, "indexed", "no"); return null; }
          return r.json();
        })
        .then(function (data) {
          if (!data) return;
          var hits = (data.chunks || []).length;
          setFlag(row, "indexed", hits > 0 ? "yes" : "no");
        })
        .catch(function () { setFlag(row, "indexed", "no"); });
    }

    function refreshAll() {
      var rows = table.querySelectorAll("[data-library-row]");
      rows.forEach(function (row) {
        var pid = row.getAttribute("data-paper-id");
        if (pid) checkStatus(pid, row);
      });
    }

    if (refreshBtn) {
      refreshBtn.addEventListener("click", refreshAll);
    }

    function callAction(paperId, action, row, btn) {
      setRowStatus(row, "Running " + action + "...");
      if (btn) btn.disabled = true;

      var method = "POST";
      var url = null;

      if (action === "reparse")     url = "/parsing/parse/" + encodeURIComponent(paperId);
      else if (action === "reindex")     url = "/indexing/index/" + encodeURIComponent(paperId);
      else if (action === "build-graph") url = "/graph/build/" + encodeURIComponent(paperId);
      else if (action === "process") {
        fetch("/workflows/process/" + encodeURIComponent(paperId), {
          method: "POST",
          headers: { "Content-Type": "application/json" },
        })
          .then(function (r) { return r.ok ? r.json() : Promise.reject(new Error("HTTP " + r.status)); })
          .then(function (job) { window.location.href = "/ui/workflows/" + job.job_id; })
          .catch(function (err) {
            setRowStatus(row, "Failed: " + err.message);
            if (btn) btn.disabled = false;
          });
        return;
      }
      else if (action === "delete") {
        if (!window.confirm("Delete this paper from the library?")) {
          if (btn) btn.disabled = false;
          setRowStatus(row, "");
          return;
        }
        method = "DELETE";
        url = "/library/papers/" + encodeURIComponent(paperId);
      }

      if (!url) {
        setRowStatus(row, "Unknown action");
        if (btn) btn.disabled = false;
        return;
      }

      fetch(url, {
        method: method,
        headers: { "Content-Type": "application/json" },
      })
        .then(function (r) {
          if (!r.ok) return r.json().then(function (j) {
            throw new Error(j.detail || ("HTTP " + r.status));
          }).catch(function () { throw new Error("HTTP " + r.status); });
          return r.json().catch(function () { return {}; });
        })
        .then(function () {
          if (action === "delete") {
            row.parentNode.removeChild(row);
            return;
          }
          setRowStatus(row, "Done: " + action);
          if (btn) btn.disabled = false;
          checkStatus(paperId, row);
        })
        .catch(function (err) {
          setRowStatus(row, "Failed: " + err.message);
          if (btn) btn.disabled = false;
        });
    }

    table.addEventListener("click", function (ev) {
      var target = ev.target;
      if (!(target instanceof HTMLElement)) return;
      var action = target.getAttribute("data-lib-action");
      if (!action) return;

      var row = target.closest("[data-library-row]");
      if (!row) return;
      var paperId = row.getAttribute("data-paper-id");
      if (!paperId) return;

      callAction(paperId, action, row, target);
    });
  })();

  // ── Analyze tab ─────────────────────────────────────────
  (function initAnalyzeTab() {
    var form = document.getElementById("sm-analyze-form");
    if (!form) return;

    var typeEl        = document.getElementById("sm-analyze-type");
    var paperEl       = document.getElementById("sm-analyze-paper");
    var topKEl        = document.getElementById("sm-analyze-top-k");
    var queryEl       = document.getElementById("sm-analyze-query");
    var sectionEl     = document.getElementById("sm-analyze-section");
    var styleEl       = document.getElementById("sm-analyze-style");
    var instructionEl = document.getElementById("sm-analyze-instruction");
    var submitEl      = document.getElementById("sm-analyze-submit");
    var statusEl      = document.getElementById("sm-analyze-status");

    var resSection = document.getElementById("sm-analyze-result-section");
    var weakEl     = document.getElementById("sm-analyze-weak-warn");
    var outputEl   = document.getElementById("sm-analyze-output");
    var codePre    = document.getElementById("sm-analyze-code");
    var codeEl     = codePre.querySelector("code");

    var citBlock  = resSection.querySelector("[data-citation-block]");
    var citChips  = resSection.querySelector("[data-citation-chips]");
    var citList   = resSection.querySelector("[data-citation-list]");

    function showField(name, visible) {
      var wrap = form.querySelector('[data-analyze-field="' + name + '"]');
      if (wrap) wrap.hidden = !visible;
    }

    function applyTypeUI() {
      var t = typeEl.value;
      showField("query", t === "qa" || t === "explain-persian");
      showField("section-name", t === "summarize-section");
      showField("persian-style", t === "explain-persian" || t === "summarize-persian");
      showField("instruction", t === "generate-code");
    }

    typeEl.addEventListener("change", applyTypeUI);
    applyTypeUI();

    function clearOutput() {
      resSection.hidden = true;
      weakEl.hidden = true;
      outputEl.textContent = "";
      outputEl.removeAttribute("dir");
      codePre.hidden = true;
      codeEl.textContent = "";
      if (citBlock) citBlock.hidden = true;
      if (citChips) citChips.innerHTML = "";
      if (citList) citList.innerHTML = "";
    }

    function renderCitations(citations) {
      if (!citBlock || !citChips || !citList) return;
      if (!Array.isArray(citations) || citations.length === 0) {
        citBlock.hidden = true;
        return;
      }
      citChips.innerHTML = "";
      citList.innerHTML = "";

      citations.forEach(function (c) {
        var label = "[" + (c.paper_title || "?") + ", " +
                    (c.section_name || "?") +
                    (c.page_number ? ", p." + c.page_number : "") + "]";

        var chip = document.createElement("li");
        chip.className = "sm-citation-chip";
        chip.textContent = label;
        citChips.appendChild(chip);

        var li = document.createElement("li");
        li.className = "sm-citation-detail";
        li.textContent = label + " chunk=" + (c.chunk_id || "") +
                         " paper_id=" + (c.paper_id || "");
        citList.appendChild(li);
      });
      citBlock.hidden = false;
    }

    function renderResult(payload, kind) {
      resSection.hidden = false;
      var weak = Boolean(payload.weak_context);
      weakEl.hidden = !weak;

      if (kind === "code") {
        outputEl.hidden = true;
        codePre.hidden = false;
        codeEl.textContent = payload.code || "";
      } else if (kind === "persian") {
        outputEl.hidden = false;
        codePre.hidden = true;
        outputEl.setAttribute("dir", "rtl");
        outputEl.textContent = payload.explanation || "";
      } else {
        outputEl.hidden = false;
        codePre.hidden = true;
        outputEl.removeAttribute("dir");
        if (kind === "qa") {
          outputEl.textContent = payload.answer || "";
        } else if (kind === "summary") {
          outputEl.textContent = payload.summary || "";
        } else {
          outputEl.textContent = JSON.stringify(payload, null, 2);
        }
      }

      renderCitations(payload.citations || []);
    }

    function endpointFor(t) {
      if (t === "qa") return "/analysis/qa";
      if (t === "summarize") return "/analysis/summarize";
      if (t === "summarize-section") return "/analysis/summarize-section";
      if (t === "explain-persian") return "/analysis/explain-persian";
      if (t === "summarize-persian") return "/analysis/summarize-persian";
      if (t === "generate-code") return "/analysis/generate-code";
      return null;
    }

    function buildPayload(t) {
      var topK  = parseInt(topKEl.value || "5", 10);
      var pid   = paperEl.value || null;
      var query = (queryEl.value || "").trim();
      var modeEl = form.querySelector('input[name="retrieval_mode"]:checked');
      var mode  = modeEl ? modeEl.value : "dense";

      if (t === "qa") {
        if (!query) throw new Error("Question is required.");
        return {
          question: query,
          paper_ids: pid ? [pid] : null,
          top_k: topK,
          retrieval_mode: mode,
        };
      }
      if (t === "summarize") {
        return {
          paper_ids: pid ? [pid] : null,
          top_k: topK,
          retrieval_mode: mode,
        };
      }
      if (t === "summarize-persian") {
        return {
          paper_ids: pid ? [pid] : null,
          top_k: topK,
          style: styleEl.value || "summary",
          retrieval_mode: mode,
        };
      }
      if (t === "summarize-section") {
        if (!pid) throw new Error("Select a paper.");
        var sec = (sectionEl.value || "").trim();
        if (!sec) throw new Error("Section name is required.");
        return {
          paper_id: pid,
          section_name: sec,
          top_k: topK,
          retrieval_mode: mode,
        };
      }
      if (t === "explain-persian") {
        if (!query) throw new Error("Question is required.");
        return {
          question: query,
          paper_ids: pid ? [pid] : null,
          top_k: topK,
          style: styleEl.value || "summary",
          retrieval_mode: mode,
        };
      }
      if (t === "generate-code") {
        if (!pid) throw new Error("Select a paper.");
        var body = {
          paper_id: pid,
          top_k: topK,
          language: "python",
          retrieval_mode: mode,
        };
        var instr = (instructionEl.value || "").trim();
        if (instr) body.instruction = instr;
        return body;
      }
      throw new Error("Unknown analysis type.");
    }

    function resultKindFor(t) {
      if (t === "qa") return "qa";
      if (t === "summarize" || t === "summarize-section") return "summary";
      if (t === "explain-persian" || t === "summarize-persian") return "persian";
      if (t === "generate-code") return "code";
      return "raw";
    }

    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      clearOutput();

      var t = typeEl.value;
      var url = endpointFor(t);
      if (!url) {
        statusEl.textContent = "Unknown analysis type.";
        return;
      }

      var payload;
      try { payload = buildPayload(t); }
      catch (err) {
        statusEl.textContent = err.message;
        return;
      }

      submitEl.disabled = true;
      statusEl.textContent = "Running...";

      fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      })
        .then(function (res) {
          if (!res.ok) return res.json().then(function (j) {
            throw new Error(j.detail || ("HTTP " + res.status));
          });
          return res.json();
        })
        .then(function (data) {
          statusEl.textContent = "";
          renderResult(data, resultKindFor(t));
        })
        .catch(function (err) {
          statusEl.textContent = "Analysis failed: " + err.message;
        })
        .finally(function () {
          submitEl.disabled = false;
        });
    });
  })();

  // ── Compare tab ─────────────────────────────────────────
  (function initCompareTab() {
    var form = document.getElementById("sm-compare-form");
    if (!form) return;

    var aEl        = document.getElementById("sm-compare-paper-a");
    var bEl        = document.getElementById("sm-compare-paper-b");
    var topKEl     = document.getElementById("sm-compare-top-k");
    var aspectsEl  = document.getElementById("sm-compare-aspects");
    var submitEl   = document.getElementById("sm-compare-submit");
    var statusEl   = document.getElementById("sm-compare-status");
    var resSection = document.getElementById("sm-compare-result-section");
    var headerEl   = document.getElementById("sm-compare-header");
    var listEl     = document.getElementById("sm-compare-aspects-list");

    function parseAspects(raw) {
      var parts = (raw || "").split(",");
      var out = [];
      parts.forEach(function (p) {
        var v = p.trim();
        if (v) out.push(v);
      });
      return out.slice(0, 10);
    }

    function buildCitationChips(list) {
      var ul = document.createElement("ul");
      ul.className = "sm-citations-chips";
      (list || []).forEach(function (c) {
        var label = "[" + (c.paper_title || "?") + ", " +
                    (c.section_name || "?") +
                    (c.page_number ? ", p." + c.page_number : "") + "]";
        var li = document.createElement("li");
        li.className = "sm-citation-chip";
        li.textContent = label;
        ul.appendChild(li);
      });
      return ul;
    }

    function buildSideCard(title, summary, weak, citations) {
      var card = document.createElement("div");
      card.className = "sm-compare-side";

      var head = document.createElement("div");
      head.className = "sm-compare-side-head";
      head.textContent = title;
      card.appendChild(head);

      if (weak) {
        var w = document.createElement("div");
        w.className = "sm-error";
        w.textContent = "Weak context — interpret with caution.";
        card.appendChild(w);
      }

      var body = document.createElement("div");
      body.className = "sm-compare-side-body";
      body.textContent = summary || "";
      card.appendChild(body);

      card.appendChild(buildCitationChips(citations));
      return card;
    }

    function buildDifferencesRow(differences) {
      var wrap = document.createElement("div");
      wrap.className = "sm-compare-differences";

      var head = document.createElement("div");
      head.className = "sm-compare-differences-head";
      head.textContent = "Differences";
      wrap.appendChild(head);

      var body = document.createElement("div");
      body.className = "sm-compare-differences-body";
      body.textContent = differences || "";
      wrap.appendChild(body);

      return wrap;
    }

    function renderResult(data) {
      listEl.innerHTML = "";
      headerEl.textContent =
        "Paper A: " + (data.paper_id_a || "") +
        "   Paper B: " + (data.paper_id_b || "");

      (data.aspects || []).forEach(function (asp) {
        var block = document.createElement("div");
        block.className = "sm-compare-aspect";

        var title = document.createElement("h3");
        title.className = "sm-compare-aspect-title";
        title.textContent = asp.aspect || "";
        block.appendChild(title);

        if (asp.differences) {
          block.appendChild(buildDifferencesRow(asp.differences));
        }

        var grid = document.createElement("div");
        grid.className = "sm-compare-grid";
        grid.appendChild(buildSideCard(
          "Paper A", asp.summary_a, asp.weak_a, asp.citations_a
        ));
        grid.appendChild(buildSideCard(
          "Paper B", asp.summary_b, asp.weak_b, asp.citations_b
        ));
        block.appendChild(grid);

        listEl.appendChild(block);
      });

      resSection.hidden = false;
    }

    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      resSection.hidden = true;

      var a = aEl.value;
      var b = bEl.value;
      if (!a || !b) {
        statusEl.textContent = "Select both papers.";
        return;
      }
      if (a === b) {
        statusEl.textContent = "Please pick two different papers.";
        return;
      }

      var aspects = parseAspects(aspectsEl.value);
      if (aspects.length === 0) {
        statusEl.textContent = "At least one aspect is required.";
        return;
      }

            var modeEl = form.querySelector('input[name="retrieval_mode"]:checked');
      var mode = modeEl ? modeEl.value : "hybrid";
      var payload = {
        paper_id_a: a,
        paper_id_b: b,
        aspects: aspects,
        top_k: parseInt(topKEl.value || "3", 10),
        retrieval_mode: mode,
      };

      submitEl.disabled = true;
      statusEl.textContent = "Comparing...";

      fetch("/analysis/compare", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      })
        .then(function (res) {
          if (!res.ok) return res.json().then(function (j) {
            throw new Error(j.detail || ("HTTP " + res.status));
          });
          return res.json();
        })
        .then(function (data) {
          statusEl.textContent = "";
          renderResult(data);
        })
        .catch(function (err) {
          statusEl.textContent = "Compare failed: " + err.message;
        })
        .finally(function () {
          submitEl.disabled = false;
        });
    });
  })();

  // ── Graph tab ───────────────────────────────────────────
  (function initGraphTab() {
    var form = document.getElementById("sm-graph-form");
    if (!form) return;

    var paperEl    = document.getElementById("sm-graph-paper");
    var queryEl    = document.getElementById("sm-graph-query");
    var hopsEl     = document.getElementById("sm-graph-max-hops");
    var maxNodesEl = document.getElementById("sm-graph-max-nodes");
    var submitEl   = document.getElementById("sm-graph-submit");
    var buildEl    = document.getElementById("sm-graph-build");
    var statusEl   = document.getElementById("sm-graph-status");
    var resSection = document.getElementById("sm-graph-result-section");
    var canvasEl   = document.getElementById("sm-graph-canvas");
    var statsEl    = document.getElementById("sm-graph-stats");

    var NODE_COLORS = {
      method:    "#3C3633",
      dataset:   "#747264",
      metric:    "#E0CCBE",
      task:      "#3C3633",
      model:     "#747264",
      component: "#E0CCBE",
    };

    function collectChecked(name) {
      var arr = [];
      form.querySelectorAll("input[name='" + name + "']:checked").forEach(function (b) {
        arr.push(b.value);
      });
      return arr;
    }

    function withinFilters(node, edge, allowedNodeTypes, allowedRelationTypes) {
      if (node && allowedNodeTypes.length > 0 && allowedNodeTypes.indexOf(node.node_type) < 0) {
        return false;
      }
      if (edge && allowedRelationTypes.length > 0 &&
          allowedRelationTypes.indexOf(edge.relation_type) < 0) {
        return false;
      }
      return true;
    }

    function buildVisData(nodes, edges, allowedNodeTypes, allowedRelationTypes) {
      var visNodes = [];
      var visEdges = [];
      var keptNodeIds = {};

      (nodes || []).forEach(function (n) {
        if (!withinFilters(n, null, allowedNodeTypes, allowedRelationTypes)) return;
        keptNodeIds[n.node_id] = true;
        visNodes.push({
          id: n.node_id,
          label: n.label || n.normalized_label || n.node_id,
          title: (n.node_type || "") + ": " + (n.label || ""),
          color: {
            background: NODE_COLORS[n.node_type] || "#E0CCBE",
            border: "#3C3633",
          },
          font: {
            color: (n.node_type === "method" || n.node_type === "task"
                    || n.node_type === "model") ? "#EEEDEB" : "#3C3633",
          },
          shape: "dot",
          size: 16,
        });
      });

      (edges || []).forEach(function (e) {
        if (!withinFilters(null, e, allowedNodeTypes, allowedRelationTypes)) return;
        if (!keptNodeIds[e.source_node_id] || !keptNodeIds[e.target_node_id]) return;
        visEdges.push({
          id: e.edge_id,
          from: e.source_node_id,
          to: e.target_node_id,
          label: e.relation_type || "",
          arrows: "to",
          color: { color: "#747264" },
          font: { color: "#3C3633", size: 11, align: "middle" },
        });
      });

      return { nodes: visNodes, edges: visEdges };
    }

    function ensureVisAvailable() {
      if (typeof window.vis === "undefined" || !window.vis.Network) {
        statusEl.textContent =
          "Graph library failed to load. Check /ui-static/vendor/vis-network.min.js";
        return false;
      }
      return true;
    }

    var currentNetwork = null;

    function renderGraph(nodes, edges, allowedNodeTypes, allowedRelationTypes) {
      if (!ensureVisAvailable()) return;

      var data = buildVisData(nodes, edges, allowedNodeTypes, allowedRelationTypes);
      statsEl.textContent =
        data.nodes.length + " nodes / " + data.edges.length + " edges";

      if (currentNetwork) {
        currentNetwork.destroy();
        currentNetwork = null;
      }

      var options = {
        physics: {
          stabilization: { iterations: 120 },
          barnesHut: {
            gravitationalConstant: -3000,
            springLength: 140,
            avoidOverlap: 0.4,
          },
        },
        interaction: {
          hover: true,
          navigationButtons: false,
        },
        edges: {
          smooth: { type: "dynamic" },
        },
      };

      currentNetwork = new window.vis.Network(
        canvasEl,
        {
          nodes: new window.vis.DataSet(data.nodes),
          edges: new window.vis.DataSet(data.edges),
        },
        options
      );

      resSection.hidden = false;
    }

    function loadFullGraph(paperId, allowedNodeTypes, allowedRelationTypes) {
      statusEl.textContent = "Loading graph...";
      submitEl.disabled = true;
      return fetch("/graph/" + encodeURIComponent(paperId))
        .then(function (r) {
          if (!r.ok) return r.json().then(function (j) {
            throw new Error(j.detail || ("HTTP " + r.status));
          });
          return r.json();
        })
        .then(function (graph) {
          statusEl.textContent = "";
          renderGraph(
            graph.nodes || [],
            graph.edges || [],
            allowedNodeTypes,
            allowedRelationTypes
          );
        })
        .catch(function (err) {
          statusEl.textContent = "Load failed: " + err.message;
          throw err;
        })
        .finally(function () {
          submitEl.disabled = false;
        });
    }

    function searchGraph(paperId, query, allowedNodeTypes, allowedRelationTypes) {
      statusEl.textContent = "Searching graph...";
      submitEl.disabled = true;
      var payload = {
        query: query,
        paper_id: paperId,
        node_types: allowedNodeTypes,
        relation_types: allowedRelationTypes,
        max_hops: parseInt(hopsEl.value || "2", 10),
        max_nodes: parseInt(maxNodesEl.value || "50", 10),
        include_evidence: false,
      };
      return fetch("/graph/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      })
        .then(function (r) {
          if (!r.ok) return r.json().then(function (j) {
            throw new Error(j.detail || ("HTTP " + r.status));
          });
          return r.json();
        })
        .then(function (resp) {
          statusEl.textContent = "";
          var sub = resp.subgraph || {};
          renderGraph(
            sub.nodes || resp.matched_nodes || [],
            sub.edges || resp.edges || [],
            allowedNodeTypes,
            allowedRelationTypes
          );
        })
        .catch(function (err) {
          statusEl.textContent = "Search failed: " + err.message;
          throw err;
        })
        .finally(function () {
          submitEl.disabled = false;
        });
    }

    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var pid = paperEl.value;
      if (!pid) {
        statusEl.textContent = "Select a paper.";
        return;
      }
      var allowedNodeTypes = collectChecked("node_types");
      var allowedRelationTypes = collectChecked("relation_types");
      var query = (queryEl.value || "").trim();

      if (query) {
        searchGraph(pid, query, allowedNodeTypes, allowedRelationTypes);
      } else {
        loadFullGraph(pid, allowedNodeTypes, allowedRelationTypes);
      }
    });

    buildEl.addEventListener("click", function () {
      var pid = paperEl.value;
      if (!pid) {
        statusEl.textContent = "Select a paper first.";
        return;
      }
      buildEl.disabled = true;
      statusEl.textContent = "Building graph...";
      fetch("/graph/build/" + encodeURIComponent(pid), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
      })
        .then(function (r) {
          if (!r.ok) return r.json().then(function (j) {
            throw new Error(j.detail || ("HTTP " + r.status));
          });
          return r.json();
        })
        .then(function (info) {
          statusEl.textContent =
            "Built: " + (info.node_count || 0) + " nodes, " +
            (info.edge_count || 0) + " edges";
        })
        .catch(function (err) {
          statusEl.textContent = "Build failed: " + err.message;
        })
        .finally(function () {
          buildEl.disabled = false;
        });
    });
  })();

  // ── Settings tab ────────────────────────────────────────
  (function initSettingsTab() {
    var form = document.getElementById("sm-settings-form");
    if (!form) return;

    var editableEl = document.getElementById("sm-settings-editable");
    var readonlyEl = document.getElementById("sm-settings-readonly");
    var envPathEl  = document.getElementById("sm-settings-env-path");
    var reloadBtn  = document.getElementById("sm-settings-reload");
    var saveBtn    = document.getElementById("sm-settings-save");
    var statusEl   = document.getElementById("sm-settings-status");

    function buildEditableRow(key, info) {
      var row = document.createElement("div");
      row.className = "sm-settings-row";

      var label = document.createElement("label");
      label.className = "sm-form-label";
      label.setAttribute("for", "sm-set-" + key);
      label.textContent = key;
      row.appendChild(label);

      var input = document.createElement("input");
      input.className = "sm-input";
      input.type = info.masked ? "password" : "text";
      input.id = "sm-set-" + key;
      input.name = key;
      input.placeholder = info.masked
        ? (info.display || "(not set)")
        : "";
      input.value = info.masked ? "" : (info.value || "");
      row.appendChild(input);

      var hint = document.createElement("div");
      hint.className = "sm-muted sm-settings-hint";
      hint.textContent = info.masked
        ? ("Current: " + (info.display || "(not set)") +
           " — leave blank to keep unchanged.")
        : "";
      row.appendChild(hint);

      return row;
    }

    function buildReadonlyRow(key, value) {
      var row = document.createElement("div");
      row.className = "sm-settings-row";

      var label = document.createElement("div");
      label.className = "sm-form-label";
      label.textContent = key;
      row.appendChild(label);

      var val = document.createElement("code");
      val.className = "sm-settings-readonly-value";
      val.textContent = value === "" ? "(not set)" : value;
      row.appendChild(val);

      return row;
    }

    function renderConfig(cfg) {
      envPathEl.textContent = cfg.env_file || "";

      editableEl.innerHTML = "";
      (cfg.editable_keys || []).forEach(function (key) {
        var info = (cfg.editable || {})[key];
        if (!info) return;
        editableEl.appendChild(buildEditableRow(key, info));
      });

      readonlyEl.innerHTML = "";
      Object.keys(cfg.read_only || {}).forEach(function (key) {
        readonlyEl.appendChild(buildReadonlyRow(key, cfg.read_only[key]));
      });
    }

    function loadConfig() {
      statusEl.textContent = "Loading...";
      fetch("/settings/config")
        .then(function (r) {
          if (!r.ok) throw new Error("HTTP " + r.status);
          return r.json();
        })
        .then(function (cfg) {
          statusEl.textContent = "";
          renderConfig(cfg);
        })
        .catch(function (err) {
          statusEl.textContent = "Failed to load: " + err.message;
        });
    }

    loadConfig();

    reloadBtn.addEventListener("click", function () {
      loadConfig();
    });

    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var payload = {};

      form.querySelectorAll("input").forEach(function (input) {
        var key = input.name;
        if (!key) return;
        var value = input.value;
        // For password fields, only include if user typed something (else keep unchanged).
        if (input.type === "password" && value === "") return;
        payload[key] = value;
      });

      saveBtn.disabled = true;
      statusEl.textContent = "Saving...";

      fetch("/settings/config", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      })
        .then(function (r) {
          if (!r.ok) return r.json().then(function (j) {
            throw new Error(j.detail || ("HTTP " + r.status));
          });
          return r.json();
        })
        .then(function (resp) {
          var keys = (resp.updated_keys || []).join(", ") || "(none)";
          statusEl.textContent =
            "Saved: " + keys + ". Restart required to apply changes.";
          loadConfig();
        })
        .catch(function (err) {
          statusEl.textContent = "Save failed: " + err.message;
        })
        .finally(function () {
          saveBtn.disabled = false;
        });
    });
  })();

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
