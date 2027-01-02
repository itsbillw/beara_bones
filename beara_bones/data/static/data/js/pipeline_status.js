(() => {
  "use strict";

  const POLL_INTERVAL_MS = 2500;
  // A queued job can take a few seconds to start (the worker polls for work, a
  // subprocess has to boot Django). Keep polling this many times before giving up.
  const START_GRACE_POLLS = 12;
  let pollTimer = null;
  let wasRunning = false;
  let awaitingStart = 0;
  // The last finished batch that isn't news to this page; undefined until the page has looked.
  // last_batch stays filled for ever, so only another id is a result to show.
  let seenBatch;
  // The notice about the last result, so that the next refresh can close it.
  let resultNotice;

  const NOT_ON_SITE =
    "The new data couldn't be put on the site, which still shows the data from before. Press Refresh again. If it fails again, ask Claude.";

  // The newest batch that had finished, or while something holds the lock, the one before it.
  function batchId(status) {
    const id = status.running ? status.earlier_batch : status.last_batch?.id;
    return id ?? null;
  }

  function leagues(count) {
    return count === 1 ? "league" : "leagues";
  }

  // The batch that finished since the last one this page knew of, or null.
  function newBatch(status) {
    const id = batchId(status);
    return seenBatch !== undefined && id !== null && id !== seenBatch
      ? status.last_batch
      : null;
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

  function span(className, text) {
    const el = document.createElement("span");
    el.className = className;
    el.textContent = text;
    return el;
  }

  function chipContent(kind, text, detail) {
    const pill = span(`pipeline-chip pipeline-chip-${kind}`, "");
    if (kind === "running") {
      const spinner = span("pipeline-chip-spinner", "");
      spinner.setAttribute("aria-hidden", "true");
      pill.append(spinner);
    }
    pill.append(text);
    if (detail) pill.append(span("pipeline-chip-detail", detail));
    return pill;
  }

  function resultChip(batch) {
    if (batch.publish_failed) {
      return chipContent("warning", "Site not updated");
    }
    if (batch.refused.length) {
      const count = batch.refused.length + batch.failed;
      return chipContent("warning", `${count} ${leagues(count)} not updated`);
    }
    if (batch.nothing_new) return chipContent("success", "Nothing new");
    if (batch.outcome === "success") {
      return chipContent("success", "Updated just now");
    }
    if (batch.outcome === "partial") {
      return chipContent("warning", "Completed with errors");
    }
    return chipContent("error", "Refresh failed");
  }

  // `batch` is a result to report: one that finished while this page watched.
  function chipFor(status, batch) {
    if (status.queued) return chipContent("running", "Starting…");
    if (status.running) {
      const done = status.completed + status.failed;
      const progress =
        status.total_pairs > 0
          ? `Running ${done}/${status.total_pairs}`
          : "Running…";
      const { league_name: league, season_label: season } =
        status.current || {};
      const detail = league ? [league, season].filter(Boolean).join(" ") : "";
      return chipContent("running", progress, detail);
    }
    if (batch) return resultChip(batch);
    if (status.stale_lock) return chipContent("warning", "Run may be stuck");
    return null;
  }

  function renderChip(status, batch) {
    const chip = document.getElementById("pipeline-status-chip");
    if (!chip) return;
    const content = chipFor(status, batch);
    chip.replaceChildren(...(content ? [content] : []));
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
        const hadFocus = toggle && document.activeElement === toggle;
        // An older answer may have replaced the panel already.
        const current = document.getElementById("pipeline-activity-panel");
        if (!current) return;
        current.outerHTML = html;
        bindActivityToggle();
        const fresh = document.getElementById("pipeline-activity-toggle");
        if (wasOpen) fresh?.click();
        if (hadFocus) fresh?.focus();
      })
      .catch(() => {});
  }

  function refreshDashboardPanel() {
    // The football page re-fetches its season data when it hears this.
    document.dispatchEvent(new CustomEvent("football:refresh"));
  }

  // The words about a finished batch, and whether they stay until they are closed.
  /** @returns {{ message: string, variant?: ToastOptions["variant"], stays?: boolean }} */
  function noticeFor(batch) {
    const { outcome, refused, failed, publish_failed, nothing_new } = batch;
    const others = failed
      ? ` ${failed} other ${leagues(failed)} failed for another reason.`
      : "";
    const count = refused.length;
    if (publish_failed) {
      const also = count
        ? ` ${count} ${count === 1 ? "league was" : "leagues were"} also refused. Pipeline activity says why.`
        : "";
      return { message: `${NOT_ON_SITE}${also}${others}`, stays: true };
    }
    if (count) {
      const [first] = refused;
      // The same sentence as in the Telegram message.
      const safe = first.shows_ours ? " The site still shows ours." : "";
      const message =
        count === 1
          ? `${first.league_name} ${first.season_label} wasn't updated. ${first.reason}${safe}`
          : `${count} leagues weren't updated. Pipeline activity says why.`;
      return { message: `${message}${others}`, stays: true };
    }
    if (nothing_new) {
      const which = nothing_new === 1 ? "this league" : "these leagues";
      return {
        message: `Nothing new: the supplier has no games for ${which} yet. The site hasn't changed.`,
        variant: "info",
      };
    }
    if (outcome === "success") {
      return {
        message: "Pipeline refresh complete. Dashboard updated.",
        variant: "success",
      };
    }
    return { message: "Pipeline finished with errors." };
  }

  function reportResult(batch) {
    const { message, variant = "warning", stays } = noticeFor(batch);
    const options = stays ? { variant, duration: 0 } : { variant };
    resultNotice = window.Feedback?.toast(message, options);
    // Some leagues may have updated, even when others didn't.
    const { outcome, publish_failed, nothing_new } = batch;
    if (outcome !== "failed" && !publish_failed && !nothing_new) {
      refreshDashboardPanel();
    }
  }

  // The server no longer knows who is asking, so there is nothing more to wait for.
  function signedOut(btn) {
    pollTimer = null;
    wasRunning = false;
    btn.disabled = false;
    renderChip({});
    window.Feedback?.toast(
      "You've been signed out. That doesn't stop the refresh. Sign in again, then look in Pipeline activity.",
      { variant: "warning", duration: 0 },
    );
  }

  function handleStatusTransition(status, batch, btn) {
    if (wasRunning && !status.running) {
      if (batch) reportResult(batch);
      btn.disabled = false;
    }
    wasRunning = status.running;
    if (status.last_success_at) {
      updateLastRefreshed(status.last_success_at);
    }
  }

  function pollStatus(btn) {
    if (!btn.dataset.statusUrl) return;
    fetchStatus(btn)
      .then((status) => {
        const batch = status.running ? null : newBatch(status);
        if (status.running || batch) {
          // A run seen going: whatever finishes after it is news.
          if (status.running && seenBatch === undefined) {
            seenBatch = batchId(status);
          }
          awaitingStart = 0;
        } else if (awaitingStart > 0) {
          // Not started yet: show it as starting and look again shortly.
          if (seenBatch === undefined) seenBatch = batchId(status);
          awaitingStart -= 1;
          if (awaitingStart === 0) {
            wasRunning = false;
            btn.disabled = false;
            renderChip(status);
            window.Feedback?.toast(
              "The refresh hasn't started. Check the task worker is running.",
              { variant: "warning" },
            );
            return;
          }
          renderChip({ queued: true });
          pollTimer = setTimeout(() => {
            pollStatus(btn);
          }, POLL_INTERVAL_MS);
          return;
        }
        renderChip(status, batch);
        refreshActivityPanel(btn.dataset.activityUrl);
        handleStatusTransition(status, batch, btn);
        if (batch) seenBatch = batch.id;
        if (status.running) {
          pollTimer = setTimeout(() => {
            pollStatus(btn);
          }, POLL_INTERVAL_MS);
        } else {
          pollTimer = null;
        }
      })
      .catch((error) => {
        if (error === 403) {
          signedOut(btn);
          return;
        }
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

  function fetchStatus(btn) {
    return fetch(btn.dataset.statusUrl, {
      headers: { Accept: "application/json" },
    }).then((r) => (r.ok ? r.json() : Promise.reject(r.status)));
  }

  function resetChipFromServer(btn) {
    fetchStatus(btn)
      .then((status) => renderChip(status))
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

    let clicked = false;

    // A page drawn while something held the lock says so in its label. Whatever has finished since
    // the batch that the label names is news, even if it was over before the first look.
    const drawn = document.querySelector(
      "#pipeline-status-chip [data-earlier-batch]",
    );
    if (drawn) {
      seenBatch = drawn.getAttribute("data-earlier-batch") || null;
      btn.disabled = true;
      startPolling(btn);
    } else {
      fetchStatus(btn)
        .then((status) => {
          // After a click, the click's own look is the one that counts.
          if (clicked) return;
          seenBatch = batchId(status);
          wasRunning = status.running;
          if (status.running) {
            btn.disabled = true;
            startPolling(btn);
          }
        })
        .catch(() => {});
    }

    function startRefresh() {
      fetch(btn.dataset.url, {
        method: "POST",
        headers: {
          "X-CSRFToken": getCsrfToken(),
          "Content-Type": "application/json",
        },
      })
        .then((r) => {
          if (r.status === 202) {
            window.Feedback?.toast("Pipeline refresh started.", {
              variant: "info",
            });
            startPolling(btn, true);
            return;
          }
          if (r.status === 409) {
            window.Feedback?.toast("Pipeline is already running.", {
              variant: "warning",
            });
            // It may still be waiting in the queue.
            startPolling(btn, true);
            return;
          }
          btn.disabled = false;
          resetChipFromServer(btn);
          window.Feedback?.toast(
            `Could not start refresh (HTTP ${r.status}).`,
            {
              variant: "error",
            },
          );
        })
        .catch(() => {
          btn.disabled = false;
          resetChipFromServer(btn);
          window.Feedback?.toast("Request failed.", { variant: "error" });
        });
    }

    btn.addEventListener("click", () => {
      clicked = true;
      btn.disabled = true;
      renderChip({ queued: true });
      resultNotice?.querySelector(".btn-close").click();
      // Look first: a run may have come and gone since the page was opened.
      fetchStatus(btn)
        .then((status) => {
          seenBatch = batchId(status);
        })
        .catch(() => {})
        .then(startRefresh);
    });
  }

  document.addEventListener("DOMContentLoaded", initPipelineStatus);
})();
