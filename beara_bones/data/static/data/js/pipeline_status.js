(() => {
  "use strict";

  const POLL_INTERVAL_MS = 2500;
  // A queued job can take a few seconds to start (the worker polls for work, a
  // subprocess has to boot Django). Keep polling this many times before giving up.
  const START_GRACE_POLLS = 12;
  let pollTimer = null;
  let wasRunning = false;
  let awaitingStart = 0;
  let lastRunId = 0;

  function newestRunId(status) {
    const runs = status?.recent_runs || [];
    return runs.length ? runs[0].id : 0;
  }

  // A short run can start and finish between two polls; new runs show it happened.
  function outcomeSince(status, runId) {
    const runs = (status.recent_runs || []).filter((r) => r.id > runId);
    if (!runs.length) return null;
    const failed = runs.some((r) => r.status === "FAILED");
    const succeeded = runs.some((r) => r.status === "SUCCESS");
    if (failed && succeeded) return "partial";
    return failed ? "failed" : "success";
  }

  function getCsrfToken() {
    const match = document.cookie.match(/csrftoken=([^;]+)/);
    return match ? decodeURIComponent(match[1]) : "";
  }

  function formatRelativeTime(isoString) {
    if (!isoString) return "";
    const date = new Date(isoString);
    if (Number.isNaN(date.getTime())) return isoString;
    const seconds = Math.floor((Date.now() - date.getTime()) / 1000);
    if (seconds < 60) return "just now";
    const minutes = Math.floor(seconds / 60);
    if (minutes < 60) return `${minutes}m ago`;
    const hours = Math.floor(minutes / 60);
    if (hours < 24) return `${hours}h ago`;
    const days = Math.floor(hours / 24);
    if (days < 7) return `${days}d ago`;
    /** @type {Intl.DateTimeFormatOptions} */
    const opts = { day: "numeric", month: "short" };
    if (date.getFullYear() !== new Date().getFullYear()) opts.year = "numeric";
    return date.toLocaleDateString(undefined, opts);
  }

  function updateLastRefreshed(isoString) {
    const el = document.getElementById("pipeline-last-refreshed");
    if (!el || !isoString) return;
    let time = el.querySelector("time");
    if (!time) {
      el.insertAdjacentText("afterbegin", "Last refreshed ");
      time = document.createElement("time");
      el.firstChild.after(time);
    }
    time.setAttribute("datetime", isoString);
    time.title = new Date(isoString).toLocaleString(undefined, {
      weekday: "short",
      day: "numeric",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
    time.textContent = formatRelativeTime(isoString);
  }

  function renderChip(status) {
    const chip = document.getElementById("pipeline-status-chip");
    if (!chip) return;

    let html = "";
    if (status.queued) {
      html =
        '<span class="pipeline-chip pipeline-chip-running">' +
        '<span class="pipeline-chip-spinner" aria-hidden="true"></span>' +
        "Starting…</span>";
    } else if (status.running) {
      const progress =
        status.total_pairs > 0
          ? "Running " +
            (status.completed + status.failed) +
            "/" +
            status.total_pairs
          : "Running…";
      let detail = "";
      if (status.current?.league_name) {
        detail = `<span class="pipeline-chip-detail">${status.current.league_name}`;
        if (status.current.season_label) {
          detail += ` ${status.current.season_label}`;
        }
        detail += "</span>";
      }
      html =
        '<span class="pipeline-chip pipeline-chip-running">' +
        '<span class="pipeline-chip-spinner" aria-hidden="true"></span>' +
        progress +
        detail +
        "</span>";
    } else if (status.batch_outcome === "success") {
      html =
        '<span class="pipeline-chip pipeline-chip-success">Updated just now</span>';
    } else if (status.batch_outcome === "partial") {
      html =
        '<span class="pipeline-chip pipeline-chip-warning">Completed with errors</span>';
    } else if (status.batch_outcome === "failed") {
      html =
        '<span class="pipeline-chip pipeline-chip-error">Refresh failed</span>';
    } else if (status.stale_lock) {
      html =
        '<span class="pipeline-chip pipeline-chip-warning">Run may be stuck</span>';
    }
    chip.innerHTML = html;
  }

  function refreshActivityPanel(url) {
    const panel = document.getElementById("pipeline-activity-panel");
    if (!panel || !url) return;
    fetch(url, { headers: { Accept: "text/html" } })
      .then((r) => {
        if (!r.ok) return null;
        return r.text();
      })
      .then((html) => {
        if (!html) return;
        const toggle = document.getElementById("pipeline-activity-toggle");
        const wasOpen =
          toggle && toggle.getAttribute("aria-expanded") === "true";
        panel.outerHTML = html;
        bindActivityToggle();
        if (wasOpen) {
          const fresh = document.getElementById("pipeline-activity-toggle");
          if (fresh) fresh.click();
        }
      })
      .catch(() => {});
  }

  function refreshDashboardPanel() {
    // The football page re-fetches its season data when it hears this.
    document.dispatchEvent(new CustomEvent("football:refresh"));
  }

  function handleStatusTransition(status, btn) {
    if (wasRunning && !status.running) {
      if (status.batch_outcome === "success") {
        if (window.Feedback) {
          Feedback.toast("Pipeline refresh complete. Dashboard updated.", {
            variant: "success",
          });
        }
        refreshDashboardPanel();
      } else if (
        status.batch_outcome === "failed" ||
        status.batch_outcome === "partial"
      ) {
        if (window.Feedback) {
          Feedback.toast("Pipeline finished with errors.", {
            variant: "warning",
          });
        }
      }
      if (btn) btn.disabled = false;
    }
    wasRunning = status.running;
    if (status.last_success_at) {
      updateLastRefreshed(status.last_success_at);
    }
  }

  function pollStatus(btn) {
    const statusUrl = btn.dataset.statusUrl;
    if (!statusUrl) return;
    fetch(statusUrl, { headers: { Accept: "application/json" } })
      .then((r) => r.json())
      .then((status) => {
        const quickOutcome =
          !status.running && awaitingStart > 0
            ? outcomeSince(status, lastRunId)
            : null;
        if (status.running || quickOutcome) {
          awaitingStart = 0;
          if (quickOutcome && !status.batch_outcome) {
            status.batch_outcome = quickOutcome;
          }
        } else if (awaitingStart > 0) {
          // Not started yet: show it as starting and look again shortly.
          awaitingStart -= 1;
          if (awaitingStart === 0) {
            wasRunning = false;
            btn.disabled = false;
            renderChip(status);
            if (window.Feedback) {
              Feedback.toast(
                "The refresh hasn't started. Check the task worker is running.",
                { variant: "warning" },
              );
            }
            return;
          }
          renderChip({ queued: true });
          pollTimer = setTimeout(() => {
            pollStatus(btn);
          }, POLL_INTERVAL_MS);
          return;
        }
        renderChip(status);
        refreshActivityPanel(btn.dataset.activityUrl);
        handleStatusTransition(status, btn);
        lastRunId = Math.max(lastRunId, newestRunId(status));
        if (status.running) {
          pollTimer = setTimeout(() => {
            pollStatus(btn);
          }, POLL_INTERVAL_MS);
        } else {
          pollTimer = null;
        }
      })
      .catch(() => {
        pollTimer = setTimeout(() => {
          pollStatus(btn);
        }, POLL_INTERVAL_MS * 2);
      });
  }

  function startPolling(btn, justQueued) {
    if (pollTimer) clearTimeout(pollTimer);
    wasRunning = true;
    awaitingStart = justQueued ? START_GRACE_POLLS : 0;
    if (justQueued) renderChip({ queued: true });
    pollStatus(btn);
  }

  function resetChipFromServer(btn) {
    fetch(btn.dataset.statusUrl, { headers: { Accept: "application/json" } })
      .then((r) => r.json())
      .then(renderChip)
      .catch(() => {
        renderChip({ running: false });
      });
  }

  function bindActivityToggle() {
    const toggle = document.getElementById("pipeline-activity-toggle");
    const body = document.getElementById("pipeline-activity-body");
    if (!toggle || !body || toggle.dataset.bound === "1") return;
    toggle.dataset.bound = "1";
    toggle.addEventListener("click", () => {
      const expanded = toggle.getAttribute("aria-expanded") === "true";
      toggle.setAttribute("aria-expanded", String(!expanded));
      body.hidden = expanded;
      toggle.classList.toggle("is-open", !expanded);
    });
  }

  function initPipelineStatus() {
    const btn = /** @type {HTMLButtonElement} */ (
      document.getElementById("refresh-btn")
    );
    if (!btn) return;

    bindActivityToggle();

    const lastRefreshed = document.querySelector(
      "#pipeline-last-refreshed time",
    );
    if (lastRefreshed?.getAttribute("datetime")) {
      updateLastRefreshed(lastRefreshed.getAttribute("datetime"));
    }

    fetch(btn.dataset.statusUrl, { headers: { Accept: "application/json" } })
      .then((r) => r.json())
      .then((status) => {
        wasRunning = status.running;
        lastRunId = newestRunId(status);
        if (status.running) {
          btn.disabled = true;
          startPolling(btn);
        }
      })
      .catch(() => {});

    btn.addEventListener("click", () => {
      btn.disabled = true;

      fetch(btn.dataset.url, {
        method: "POST",
        headers: {
          "X-CSRFToken": getCsrfToken(),
          "Content-Type": "application/json",
        },
      })
        .then((r) => {
          if (r.status === 202) {
            if (window.Feedback) {
              Feedback.toast("Pipeline refresh started.", { variant: "info" });
            }
            startPolling(btn, true);
            return;
          }
          if (r.status === 409) {
            if (window.Feedback) {
              Feedback.toast("Pipeline is already running.", {
                variant: "warning",
              });
            }
            startPolling(btn);
            return;
          }
          btn.disabled = false;
          resetChipFromServer(btn);
          if (window.Feedback) {
            Feedback.toast(`Could not start refresh (HTTP ${r.status}).`, {
              variant: "error",
            });
          }
        })
        .catch(() => {
          btn.disabled = false;
          resetChipFromServer(btn);
          if (window.Feedback) {
            Feedback.toast("Request failed.", { variant: "error" });
          }
        });
    });
  }

  document.addEventListener("DOMContentLoaded", initPipelineStatus);
})();
