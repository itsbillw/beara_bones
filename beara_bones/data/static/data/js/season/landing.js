import { append, el } from "./dom.js";
import { state } from "./state.js";

/*
 * Open the page on the card that a link names: its title just under the header, and still there when slower
 * parts come in above it. Lets go for good as soon as the visitor does anything, or once all is in.
 * `loaded` is what init gave for `data`.
 */
export function land(card, loaded, data) {
  if (state.data !== data) return; // the visitor has picked another season, which the link never named
  const named = document.querySelector(`[data-card="${card}"]`);
  // On the Team tab it is the title of a chart that has the word.
  const title = named.querySelector(".fd-card-title") ?? named;
  // A chart says whose it is: the club's name is out of sight too.
  const club =
    title === named ? `${state.model.teams.get(state.team).name} · ` : "";
  append(title, [
    " ",
    // The top of the page, which says so, is out of sight.
    el("span", {
      class: "fd-card-season",
      text: `${club}${data.league.name} ${data.season.label}`,
    }),
  ]);

  // After a reload or the Back button the visitor stays where they were. So does one who did something before
  // this script came. A # in the address goes first. For privacy, some browsers don't say how the visitor came.
  const [visit] = /** @type {PerformanceNavigationTiming[]} */ (
    performance.getEntriesByType("navigation")
  );
  const visitor = window.fdVisitor; // told of all but the scroll bar by the page itself (data.html)
  if (
    visitor.signal.aborted ||
    window.location.hash ||
    window.scrollY ||
    (visit?.type ?? "navigate") !== "navigate"
  )
    return;

  let top, height;
  const place = () => {
    title.scrollIntoView({ block: "start" });
    top = title.getBoundingClientRect().top;
    height = document.body.offsetHeight;
  };
  const grown = new ResizeObserver(place);
  visitor.signal.addEventListener("abort", () => grown.disconnect());

  place();
  title.tabIndex = -1;
  // No outline: most visitors tapped a link, and would wonder at a box around the title.
  title.focus({ preventScroll: true, focusVisible: false });
  grown.observe(document.body);
  window.addEventListener(
    "scroll",
    () => {
      // Somebody dragged the scroll bar: the title moved, and nothing above it grew.
      if (
        document.body.offsetHeight === height &&
        Math.abs(title.getBoundingClientRect().top - top) > 2
      )
        visitor.abort();
    },
    { passive: true, signal: visitor.signal },
  );
  loaded.then(() => {
    // The last part is laid out in the next frame, and may still change its size in the one after.
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        if (!visitor.signal.aborted) place();
        visitor.abort();
      });
    });
  });
}
