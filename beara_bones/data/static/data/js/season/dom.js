import { state } from "./state.js";

export var root = document.getElementById("fd");

var SVG_NS = "http://www.w3.org/2000/svg";

var DAY = 86400000;

export var REDUCED_MOTION = window.matchMedia(
  "(prefers-reduced-motion: reduce)",
).matches;

export function el(tag, attrs) {
  var node = document.createElement(tag);
  setAttrs(node, attrs);
  for (var i = 2; i < arguments.length; i++) append(node, arguments[i]);
  return node;
}

export function svg(tag, attrs) {
  var node = document.createElementNS(SVG_NS, tag);
  setAttrs(node, attrs);
  for (var i = 2; i < arguments.length; i++) append(node, arguments[i]);
  return node;
}

function setAttrs(node, attrs) {
  if (!attrs) return;
  Object.keys(attrs).forEach(function (key) {
    var value = attrs[key];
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
    child.forEach(function (c) {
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
  var s = ["th", "st", "nd", "rd"],
    v = n % 100;
  return n + (s[(v - 20) % 10] || s[v] || s[0]);
}

export function signed(n) {
  return n > 0 ? "+" + n : String(n);
}

export function fmt(n, digits) {
  return n.toFixed(digits === undefined ? 2 : digits);
}

export var dateFmt = new Intl.DateTimeFormat(undefined, {
  day: "numeric",
  month: "short",
});

export var longDateFmt = new Intl.DateTimeFormat(undefined, {
  weekday: "short",
  day: "numeric",
  month: "short",
});

export var timeFmt = new Intl.DateTimeFormat(undefined, {
  hour: "2-digit",
  minute: "2-digit",
});

export var yearDateFmt = new Intl.DateTimeFormat(undefined, {
  day: "numeric",
  month: "short",
  year: "numeric",
});

export function relativeDays(date) {
  var today = new Date();
  today.setHours(0, 0, 0, 0);
  var d = new Date(date);
  d.setHours(0, 0, 0, 0);
  var days = Math.round((d - today) / DAY);
  if (days === 0) return "Today";
  if (days === 1) return "Tomorrow";
  if (days > 1 && days < 14) return "In " + days + " days";
  if (days >= 14) return "In " + Math.round(days / 7) + " weeks";
  return dateFmt.format(date);
}

export function crest(team, size, extraClass) {
  var img = el("img", {
    class: "fd-crest" + (extraClass ? " " + extraClass : ""),
    alt: "",
    width: size,
    height: size,
    loading: "lazy",
    decoding: "async",
  });
  // Crest URLs serve a 64 px copy; big ones (the spotlight) ask for the large size.
  if (team && team.crest) img.src = team.crest + (size > 40 ? "?s=lg" : "");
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
      title: "Open " + team.name,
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
  var dStr = "M" + points[0][0].toFixed(1) + "," + points[0][1].toFixed(1);
  for (var i = 1; i < points.length; i++) {
    var p = points[i],
      q = points[i - 1];
    if (curved) {
      var mx = (q[0] + p[0]) / 2;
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
      dStr += "L" + p[0].toFixed(1) + "," + p[1].toFixed(1);
    }
  }
  return dStr;
}

export function pct(part, whole) {
  return whole ? Math.round((part / whole) * 100) + "%" : "–";
}

export function pressed(selector, active) {
  document.querySelectorAll(selector).forEach(function (b) {
    b.setAttribute("aria-pressed", String(b === active));
  });
}
