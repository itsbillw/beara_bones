import { on } from "./events.js";
import { state } from "./state.js";
import { REDUCED_MOTION, root, setTableView, settle } from "./dom.js";
import { lastIndex } from "./model.js";
import { drawRace } from "./race.js";
import { renderTable } from "./table.js";

const MS_PER_ROUND = REDUCED_MOTION ? 700 : 420;

/* Back to the overall table at the last matchweek, the one the payload carries. */
function tablesFallback() {
  pause();
  setTableView("overall");
  if (state.k !== lastIndex()) goTo(lastIndex(), false);
  else renderTable(false);
  settle();
  if (window.Feedback)
    window.Feedback.toast(
      "Couldn't load the earlier tables; showing the table as it stands.",
      { variant: "warning" },
    );
}

const scrub = /** @type {HTMLInputElement} */ (
  document.getElementById("fd-scrub")
);

const playBtn = /** @type {HTMLButtonElement} */ (
  document.getElementById("fd-play")
);

const mwOut = document.getElementById("fd-mw");

const latestBtns = document.querySelectorAll("[data-show-latest]");

let anim = null;

export function setupPlayer() {
  const last = lastIndex();
  scrub.min = state.raceMode === "position" ? "1" : "0";
  scrub.max = String(last);
  scrub.value = String(state.k);
  scrub.disabled = last < 1;
  playBtn.disabled = last < 1;
  updateMw();
}

function updateMw() {
  const snap = state.model.snapshots[state.k];
  const compact = window.innerWidth < 640;
  mwOut.textContent =
    state.k === 0
      ? "Kick-off"
      : compact
        ? snap.short || snap.label
        : snap.label + (state.k === lastIndex() ? " · latest" : "");
  latestBtns.forEach((btn) => {
    btn.hidden = state.k === lastIndex();
  });
  const first = Number(scrub.min);
  const last = Number(scrub.max);
  scrub.style.setProperty(
    "--fill",
    `${last > first ? ((state.k - first) / (last - first)) * 100 : 100}%`,
  );
}

function goTo(k, animate) {
  const last = lastIndex();
  k = Math.max(Number(scrub.min), Math.min(k, last));
  if (k !== state.k) {
    state.k = k;
    scrub.value = String(k);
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

export function showLatest() {
  pause();
  goTo(lastIndex(), true);
  settle();
}

function tweenTo(target, duration) {
  cancelAnimationFrame(anim);
  const from = state.t;
  const started = performance.now();
  function frame(now) {
    const f = Math.min((now - started) / duration, 1);
    const eased = 1 - (1 - f) ** 3;
    state.t = from + (target - from) * eased;
    drawRace(state.t);
    if (f < 1) anim = requestAnimationFrame(frame);
  }
  anim = requestAnimationFrame(frame);
}

function play() {
  const last = lastIndex();
  if (last < 1) return;
  if (state.k >= last) {
    state.k = Number(scrub.min);
    state.t = state.k;
    scrub.value = String(state.k);
    updateMw();
    renderTable(false);
  }
  state.playing = true;
  root.classList.add("is-playing");
  playBtn.setAttribute("aria-label", "Pause");
  settle();
  let lastTick = performance.now();
  cancelAnimationFrame(anim);
  function frame(now) {
    if (!state.playing) return;
    const dt = now - lastTick;
    lastTick = now;
    state.t = REDUCED_MOTION
      ? state.t + dt / MS_PER_ROUND
      : Math.min(state.t + dt / MS_PER_ROUND, last);
    const whole = Math.min(Math.floor(state.t), last);
    if (whole !== state.k) {
      state.k = whole;
      scrub.value = String(whole);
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

playBtn.addEventListener("click", () => {
  if (state.playing) pause();
  else play();
});

scrub.addEventListener("input", () => {
  pause();
  goTo(Number(scrub.value), true);
  settle();
});

on("tables:failed", tablesFallback);
