import { append, clear, el, opponentOf } from "./dom.js";
import { resultOf } from "./model.js";

var tip = el("div", { class: "fd-tip", role: "tooltip", hidden: true });

document.body.appendChild(tip);

export function showTip(content, x, y) {
  clear(tip);
  append(tip, content);
  tip.hidden = false;
  var rect = tip.getBoundingClientRect();
  var left = Math.min(x + 14, window.innerWidth - rect.width - 8);
  if (left < 8) left = 8;
  var top = y - rect.height - 12;
  if (top < 8) top = y + 18;
  tip.style.transform =
    "translate(" + Math.round(left) + "px," + Math.round(top) + "px)";
}

export function hideTip() {
  tip.hidden = true;
}

export function matchLine(match, teamId) {
  var res = resultOf(match, teamId);
  var opp = opponentOf(match, teamId);
  return el(
    "div",
    { class: "fd-tip-match" },
    el("span", {
      class: "fd-pill fd-pill--" + res.r.toLowerCase(),
      text: res.r,
    }),
    el("span", {
      text: res.gf + "–" + res.ga + " " + (res.home ? "vs " : "at ") + opp.name,
    }),
  );
}
