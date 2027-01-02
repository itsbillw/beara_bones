/*
 * The Share menu: a preview of a card's link, "Copy link", and the device's own menu of apps. There is one menu
 * for all the cards. controls.js loads this file when a Share button is first pressed.
 */
import { el, root } from "./dom.js";
import { lastIndex } from "./model.js";
import { state } from "./state.js";

const CLUB_CARDS = ["club", "finish", "position", "rating"];
// A second press this soon is the other half of a double click, which opens the menu and doesn't close it again.
const DOUBLE_CLICK = 500;

const matchweek = /** @type {HTMLSelectElement} */ (
  document.getElementById("fd-fixtures-pick")
);

// The browser keeps the menu by its button, also while the page scrolls.
const FOLLOWS = CSS.supports("position-area: bottom");

let opener = null; // the button whose menu is open, or was last
let openedAt = 0;
let closing = false; // the press under way closes the menu: the browser does that before the click comes
let placedAt = 0; // how far down the screen the button was, where the menu can't follow it
let shared = null; // what the open menu shares, from linkOf()
let sending = false; // the device's own menu is open

/* What the card's link says, as it is on the screen now: the words of data/share_link.py, in their order. */
function wordsOf(card) {
  const { data, k } = state;
  const club = CLUB_CARDS.includes(card);
  const race = card === "race";
  const table = card === "table";
  // The latest matchweek isn't named, so that the link keeps up with the season. Nor is the kick-off.
  const earlier = (race || table) && k > 0 && k < lastIndex();
  const words = {
    league: data.league.id,
    season: data.season.year,
    view: club && "team",
    team: club && state.team,
    show: card !== "club" && card,
    week: earlier
      ? state.model.snapshots[k].round
      : card === "fixtures" && matchweek.value,
    by: race && state.raceMode === "position" && "position",
    clubs: race && state.raceGroup !== "all" && state.raceGroup,
    table: table && state.tableView !== "overall" && state.tableView,
    against: card === "club" && state.h2hPicked && state.h2hOpponent,
    v: root.dataset.update,
  };
  return Object.entries(words).filter(([, value]) => value);
}

function linkOf(button) {
  const card = button.dataset.share;
  const query = new URLSearchParams(wordsOf(card));
  const { league, season } = state.data;
  // As _title in data/headlines.py: "Arsenal, Elo rating: Premier League 2025/26".
  const name = button.getAttribute("aria-label").slice("Share ".length);
  const club = state.model.teams.get(state.team).name;
  const what =
    card === "club"
      ? club
      : CLUB_CARDS.includes(card)
        ? `${club}, ${name.split(",")[0]}`
        : name;
  const week = query.get("week");
  return {
    address: new URL(`${root.dataset.pageUrl}?${query}`, window.location.href)
      .href,
    picture: `${root.dataset.previewUrl}?${query}`,
    title: `${what}: ${league.name} ${season.label}`,
    when: !week
      ? "It will show the latest figures"
      : `It opens at ${week === "playoffs" ? "the play-offs" : `matchweek ${week}`}`,
  };
}

// ---------------------------------------------------------------- the menu

const frame = el("div", { class: "fd-share-picture" });
const copy = item("Copy link", copyLink);
const apps = item("Share link with an app…", shareWithApp);
const address = /** @type {HTMLInputElement} */ (
  el("input", { type: "text", readonly: true })
);
const box = el(
  "label",
  { class: "fd-share-box" },
  "Couldn't copy the link. Copy it from this box:",
  address,
);
const said = el("p", { class: "fd-share-said", role: "status" });
const menu = el(
  "div",
  {
    class: "dropdown-menu dropdown-menu-end fd-share-menu",
    role: "dialog",
    popover: true,
  },
  el("p", { class: "fd-share-head", text: "How your link will look" }),
  frame,
  copy,
  navigator.share ? apps : null,
  box,
  said,
);
root.append(menu);

// Not a .dropdown-item: those close their menu at once, before anybody could read what happened.
function item(text, onclick) {
  return el("button", {
    type: "button",
    class: "fd-share-item",
    text,
    onclick,
  });
}

const isOpen = () => menu.matches(":popover-open");

/* Open the menu under a card's Share button, or close it if it is that button's already. */
export function openShare(button) {
  const wasOpen = closing || (isOpen() && opener === button);
  closing = false;
  if (isOpen()) menu.hidePopover();
  // The card may have gone while this file was loading.
  if (wasOpen || !button.getClientRects().length) return;
  opener = button;
  shared = linkOf(button);
  menu.setAttribute("aria-label", button.getAttribute("aria-label"));
  said.textContent = "";
  box.hidden = true;
  showPicture();
  button.focus({ preventScroll: true }); // the browser gives the focus back to where it was
  // For season.css. The charts' buttons are copies of another, so the name may have been copied too.
  root.querySelectorAll("[data-share]").forEach((other) => {
    /** @type {HTMLElement} */ (other).style.setProperty(
      "anchor-name",
      other === button ? "--fd-share" : "",
    );
  });
  menu.showPopover({ source: button });
  if (!FOLLOWS) placeByButton();
  copy.focus({ preventScroll: !FOLLOWS });
}

/* For a browser that can't tie the menu to its button, as in home/js/ui.js. Above it if there is no room below. */
function placeByButton() {
  const { top, bottom, right } = opener.getBoundingClientRect();
  placedAt = top;
  const { offsetHeight: height, offsetWidth: width } = menu;
  const fits = bottom + 4 + height <= window.innerHeight;
  Object.assign(menu.style, {
    position: "fixed",
    margin: "0",
    top: `${fits ? bottom + 4 : Math.max(8, top - 4 - height)}px`,
    left: `${Math.max(8, right - width)}px`,
  });
}

/* The picture that an app will show. Apps get the site's mascot while one can't be drawn. That isn't how the link
   will look later, so it isn't shown: it is a PNG, and ours are JPEGs. */
async function showPicture() {
  const mine = shared;
  const words = el("p", { text: "Drawing the preview…" });
  const image = /** @type {HTMLImageElement} */ (
    el("img", { alt: `Preview of ${mine.title}` })
  );
  frame.replaceChildren(words);
  let drawn = false;
  try {
    const answer = await fetch(mine.picture);
    if (answer.ok && answer.headers.get("Content-Type") === "image/jpeg") {
      await answer.blob(); // all of it, so that the browser has it for the next line
      image.src = mine.picture;
      await image.decode();
      drawn = true;
    }
  } catch (error) {
    console.error("The preview could not be shown:", error);
  }
  if (mine !== shared) return; // the menu is another card's by now
  if (drawn) frame.replaceChildren(image);
  // In the same space, so that no button moves under somebody's finger.
  else
    words.textContent =
      "Couldn't draw the preview just now. Your link will still work.";
}

async function copyLink() {
  said.textContent = ""; // so that a screen reader says it again the second time
  try {
    await navigator.clipboard.writeText(shared.address);
    box.hidden = true;
    said.textContent = `Link copied. ${shared.when}`;
  } catch {
    // Not allowed, or the site isn't on https.
    box.hidden = false;
    address.value = shared.address;
    if (!FOLLOWS) placeByButton(); // the menu is taller now
    address.focus({ preventScroll: !FOLLOWS });
    address.select();
  }
}

async function shareWithApp() {
  if (sending) return; // a double click
  sending = true;
  said.textContent = "";
  try {
    await navigator.share({ title: shared.title, url: shared.address });
  } catch (error) {
    // Closing the device's menu without choosing comes here too.
    if (error.name !== "AbortError") {
      said.textContent =
        "Couldn't open your apps just now. Copy the link instead.";
      return;
    }
  } finally {
    sending = false;
  }
  menu.hidePopover();
  opener.focus({ preventScroll: true });
}

menu.addEventListener("beforetoggle", (/** @type {ToggleEvent} */ event) => {
  const open = event.newState === "open";
  opener.setAttribute("aria-expanded", String(open));
  if (open) openedAt = event.timeStamp;
});

document.addEventListener(
  "pointerdown",
  (event) => {
    const button = /** @type {Element} */ (event.target).closest(
      "[data-share]",
    );
    closing =
      isOpen() &&
      button === opener &&
      event.timeStamp - openedAt > DOUBLE_CLICK;
  },
  true,
);

// Enter, Space and a screen reader press without a pointer, perhaps after a press that slid off the button.
document.addEventListener(
  "click",
  (event) => {
    if (!event.detail) closing = false;
  },
  true,
);

// Word of a scroll from before the menu opened may come late, so this asks whether the button has moved.
if (!FOLLOWS)
  window.addEventListener(
    "scroll",
    () => {
      if (isOpen() && opener.getBoundingClientRect().top !== placedAt)
        menu.hidePopover();
    },
    { passive: true },
  );

// The keyboard stays in the menu until Esc or the end.
menu.addEventListener("keydown", (event) => {
  if (event.key !== "Tab") return;
  const stops = [...menu.querySelectorAll("button, input")].filter(
    (stop) => stop.getClientRects().length,
  );
  const ends = [stops[0], stops[stops.length - 1]];
  const [from, to] = event.shiftKey ? ends : ends.reverse();
  if (document.activeElement !== from) return;
  event.preventDefault();
  to.focus();
});
