import { state } from "./state.js";

export const root = document.getElementById("fd");

const SVG_NS = "http://www.w3.org/2000/svg";

const DAY = 86400000;

export const REDUCED_MOTION = window.matchMedia(
  "(prefers-reduced-motion: reduce)",
).matches;

/* An HTML element with its attributes ("text", "style" and "onclick" too) and children. */
/** @param {string} tag @param {Object<string, any>} [attrs] @param {any[]} children */
export function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  setAttrs(node, attrs);
  append(node, children);
  return node;
}

/** @param {string} tag @param {Object<string, any>} [attrs] @param {any[]} children */
export function svg(tag, attrs, ...children) {
  const node = document.createElementNS(SVG_NS, tag);
  setAttrs(node, attrs);
  append(node, children);
  return node;
}

function setAttrs(node, attrs) {
  if (!attrs) return;
  Object.keys(attrs).forEach((key) => {
    const value = attrs[key];
    if (value === null || value === undefined || value === false) return;
    if (key === "text") node.textContent = value;
    else if (key === "class") node.setAttribute("class", value);
    else if (key.slice(0, 2) === "on")
      node.addEventListener(key.slice(2), value);
    else if (key === "style") Object.assign(node.style, value);
    else node.setAttribute(key, value === true ? "" : value);
  });
}

export function append(node, child) {
  if (child === null || child === undefined || child === false) return;
  if (Array.isArray(child))
    child.forEach((c) => {
      append(node, c);
    });
  else
    node.appendChild(
      typeof child === "object"
        ? child
        : document.createTextNode(String(child)),
    );
}

export function clear(node) {
  while (node.firstChild) node.removeChild(node.firstChild);
  return node;
}

export function ordinal(n) {
  const s = ["th", "st", "nd", "rd"],
    v = n % 100;
  return n + (s[(v - 20) % 10] || s[v] || s[0]);
}

export function signed(n) {
  return n > 0 ? `+${n}` : points(n);
}

/* Points, which can be below zero, with a real minus sign. */
export function points(n) {
  return String(n).replace("-", "−");
}

export function fmt(n, digits) {
  return n.toFixed(digits === undefined ? 2 : digits);
}

export const dateFmt = new Intl.DateTimeFormat(undefined, {
  day: "numeric",
  month: "short",
});

export const longDateFmt = new Intl.DateTimeFormat(undefined, {
  weekday: "short",
  day: "numeric",
  month: "short",
});

export const timeFmt = new Intl.DateTimeFormat(undefined, {
  hour: "2-digit",
  minute: "2-digit",
});

export const yearDateFmt = new Intl.DateTimeFormat(undefined, {
  day: "numeric",
  month: "short",
  year: "numeric",
});

export function relativeDays(date) {
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const d = new Date(date);
  d.setHours(0, 0, 0, 0);
  const days = Math.round((d.getTime() - today.getTime()) / DAY);
  if (days === 0) return "Today";
  if (days === 1) return "Tomorrow";
  if (days > 1 && days < 14) return `In ${days} days`;
  if (days >= 14) return `In ${Math.round(days / 7)} weeks`;
  return dateFmt.format(date);
}

export function crest(team, size, extraClass) {
  const img = /** @type {HTMLImageElement} */ (
    el("img", {
      class: `fd-crest${extraClass ? ` ${extraClass}` : ""}`,
      alt: "",
      width: size,
      height: size,
      loading: "lazy",
      decoding: "async",
    })
  );
  // Crest URLs serve a 64 px copy; big ones (the spotlight) ask for the large size.
  if (team?.crest) img.src = team.crest + (size > 40 ? "?s=lg" : "");
  else img.classList.add("fd-crest--none");
  return img;
}

export function teamButton(team, label) {
  return el(
    "button",
    {
      type: "button",
      class: "fd-team-link",
      "data-team": team.id,
      title: `Open ${team.name}`,
    },
    crest(team, 20),
    el("span", { text: label || team.name }),
  );
}

export function opponentOf(match, teamId) {
  return state.model.teams.get(match.home === teamId ? match.away : match.home);
}

export function pathFor(points, curved) {
  if (!points.length) return "";
  let dStr = `M${points[0][0].toFixed(1)},${points[0][1].toFixed(1)}`;
  for (let i = 1; i < points.length; i++) {
    const p = points[i],
      q = points[i - 1];
    if (curved) {
      const mx = (q[0] + p[0]) / 2;
      dStr +=
        "C" +
        mx.toFixed(1) +
        "," +
        q[1].toFixed(1) +
        " " +
        mx.toFixed(1) +
        "," +
        p[1].toFixed(1) +
        " " +
        p[0].toFixed(1) +
        "," +
        p[1].toFixed(1);
    } else {
      dStr += `L${p[0].toFixed(1)},${p[1].toFixed(1)}`;
    }
  }
  return dStr;
}

export function pct(part, whole) {
  return whole ? `${Math.round((part / whole) * 100)}%` : "–";
}

/* A card with nothing to show has no Share button, only its space. */
export function shareable(card, on) {
  root.querySelector(`[data-share="${card}"]`).style.visibility = on
    ? ""
    : "hidden";
}

/* Press one button of a group. */
function press(group, value) {
  document.querySelectorAll(`[${group}]`).forEach((b) => {
    b.setAttribute("aria-pressed", String(b.getAttribute(group) === value));
  });
}

export function setRaceMode(mode) {
  state.raceMode = mode;
  press("data-race-mode", mode);
  document.getElementById("fd-race-sub").textContent =
    mode === "position"
      ? "League position after every matchweek, with the table zones behind. Hover a line for the result behind each step."
      : "Every team's points, matchweek by matchweek. Hover a line for the result behind each step.";
}

export function setRaceGroup(group) {
  state.raceGroup = group;
  press("data-race-group", group);
}

export function setTableView(view) {
  state.tableView = view;
  press("data-table-view", view);
}

export function currentView() {
  return root.querySelector('.fd-tab[aria-selected="true"]').dataset.view;
}

// As in data/share_link.py.
export const LINK_WORDS = "show week by clubs table against v".split(" ");

/* An address without a link's words. */
export function plain(href) {
  const url = new URL(href);
  // searchParams.delete would rewrite the rest.
  url.search = url.search
    .slice(1)
    .split("&")
    .filter((part) => !LINK_WORDS.includes(part.split("=")[0]))
    .join("&");
  return url;
}

// The address that the title and the tags are for.
export let described = window.location.search;

/* The page is no longer as its link says. */
export function settle() {
  const { href } = window.location;
  const url = plain(href);
  // Safari refuses to do this as often as the slider moves.
  if (url.href !== href) history.replaceState(null, "", url);
  described = url.search;
  describe();
}

/* The title and the page's own address for what is on the screen, as the server writes them. */
export function describe() {
  const { data, team } = state;
  const canonical = document.querySelector("[rel=canonical]");
  let address = canonical.getAttribute("href").split("?")[0];
  let title = "itsbillw - Football data";
  if (data.matches?.length) {
    title = "Football data";
    address += `?league=${data.league.id}&season=${data.season.year}`;
    if (currentView() === "team") {
      title = state.model.teams.get(team).name;
      address += `&view=team&team=${team}`;
    }
    title += `: ${data.league.name} ${data.season.label}`;
  }
  document.title = title;
  canonical.setAttribute("href", address);
  document
    .querySelector("[property='og:url']")
    .setAttribute("content", address);
}
