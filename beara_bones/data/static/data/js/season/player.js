import { on } from "./events.js";
import { state } from "./state.js";
import { REDUCED_MOTION, pressed, root } from "./dom.js";
import { lastIndex } from "./model.js";
import { drawRace } from "./race.js";
import { renderTable } from "./table.js";

var MS_PER_ROUND = REDUCED_MOTION ? 700 : 420;

/* Back to the overall table at the last matchweek, the one the payload carries. */
function tablesFallback() {
  pause();
  state.tableView = "overall";
  pressed(
    "[data-table-view]",
    document.querySelector('[data-table-view="overall"]'),
  );
  if (state.k !== lastIndex()) goTo(lastIndex(), false);
  else renderTable(false);
  if (window.Feedback)
    window.Feedback.toast(
      "Couldn't load the earlier tables; showing the table as it stands.",
      { variant: "warning" },
    );
}

var scrub = document.getElementById("fd-scrub");

var playBtn = document.getElementById("fd-play");

var mwOut = document.getElementById("fd-mw");

var anim = null;

export function setupPlayer() {
  var last = lastIndex();
  scrub.min = state.raceMode === "position" ? 1 : 0;
  scrub.max = last;
  scrub.value = state.k;
  scrub.disabled = last < 1;
  playBtn.disabled = last < 1;
  updateMw();
}

function updateMw() {
  var snap = state.model.snapshots[state.k];
  var compact = window.innerWidth < 640;
  mwOut.textContent =
    state.k === 0
      ? "Kick-off"
      : compact
        ? snap.short || snap.label
        : snap.label + (state.k === lastIndex() ? " · latest" : "");
  scrub.style.setProperty(
    "--fill",
    (scrub.max > scrub.min
      ? ((state.k - scrub.min) / (scrub.max - scrub.min)) * 100
      : 100) + "%",
  );
}

function goTo(k, animate) {
  var last = lastIndex();
  k = Math.max(Number(scrub.min), Math.min(k, last));
  if (k !== state.k) {
    state.k = k;
    scrub.value = k;
    updateMw();
    renderTable(true);
  }
  if (!animate || REDUCED_MOTION) {
    cancelAnimationFrame(anim);
    state.t = k;
    drawRace(k);
    return;
  }
  tweenTo(k, 380);
}

function tweenTo(target, duration) {
  cancelAnimationFrame(anim);
  var from = state.t;
  var started = performance.now();
  function frame(now) {
    var f = Math.min((now - started) / duration, 1);
    var eased = 1 - Math.pow(1 - f, 3);
    state.t = from + (target - from) * eased;
    drawRace(state.t);
    if (f < 1) anim = requestAnimationFrame(frame);
  }
  anim = requestAnimationFrame(frame);
}

function play() {
  var last = lastIndex();
  if (last < 1) return;
  if (state.k >= last) {
    state.k = Number(scrub.min);
    state.t = state.k;
    scrub.value = state.k;
    renderTable(false);
  }
  state.playing = true;
  root.classList.add("is-playing");
  playBtn.setAttribute("aria-label", "Pause");
  var lastTick = performance.now();
  cancelAnimationFrame(anim);
  function frame(now) {
    if (!state.playing) return;
    var dt = now - lastTick;
    lastTick = now;
    state.t = REDUCED_MOTION
      ? state.t + dt / MS_PER_ROUND
      : Math.min(state.t + dt / MS_PER_ROUND, last);
    var whole = Math.min(Math.floor(state.t), last);
    if (whole !== state.k) {
      state.k = whole;
      scrub.value = whole;
      updateMw();
      renderTable(true);
    }
    drawRace(REDUCED_MOTION ? whole : Math.min(state.t, last));
    if (state.t >= last) {
      state.t = last;
      pause();
      return;
    }
    anim = requestAnimationFrame(frame);
  }
  anim = requestAnimationFrame(frame);
}

export function pause() {
  state.playing = false;
  root.classList.remove("is-playing");
  playBtn.setAttribute("aria-label", "Play the season");
  cancelAnimationFrame(anim);
}

playBtn.addEventListener("click", function () {
  if (state.playing) pause();
  else play();
});

scrub.addEventListener("input", function () {
  pause();
  goTo(Number(scrub.value), true);
});

on("tables:failed", tablesFallback);
