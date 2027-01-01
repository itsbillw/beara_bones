import { append, el } from "./dom.js";
import { state } from "./state.js";

/*
 * Open the page on the card that a link names: its title just under the header, and still there when slower
 * parts come in above it. Lets go for good as soon as the visitor does anything, or once all is in.
 * `loaded` is what init gave.
 */
export function land(card, loaded) {
  const named = document.querySelector(`[data-card="${card}"]`);
  // On the Team tab it is the title of a chart that has the word.
  const title = named.querySelector(".fd-card-title") ?? named;
  const { league, season } = state.data;
  append(title, [
    " ",
    // The top of the page, which says so, is out of sight.
    el("span", {
      class: "fd-card-season",
      text: `${league.name} ${season.label}`,
    }),
  ]);

  // After a reload or the Back button the visitor stays where they were. So does one who scrolled before this
  // script came. A # in the address goes first. For privacy, some browsers don't say how the visitor came.
  const [visit] = /** @type {PerformanceNavigationTiming[]} */ (
    performance.getEntriesByType("navigation")
  );
  if (
    window.location.hash ||
    window.scrollY ||
    (visit?.type ?? "navigate") !== "navigate"
  )
    return;

  const visitor = new AbortController();
  let top, height;
  const place = () => {
    title.scrollIntoView({ block: "start" });
    top = title.getBoundingClientRect().top;
    height = document.body.offsetHeight;
  };
  const grown = new ResizeObserver(place);
  const letGo = () => {
    grown.disconnect();
    visitor.abort();
  };
  const listen = (type, handler) => {
    window.addEventListener(type, handler, {
      passive: true,
      signal: visitor.signal,
    });
  };

  place();
  title.tabIndex = -1;
  // No outline: most visitors tapped a link, and would wonder at a box around the title.
  title.focus({ preventScroll: true, focusVisible: false });
  grown.observe(document.body);
  ["wheel", "touchstart", "pointerdown", "keydown"].forEach((type) => {
    listen(type, letGo);
  });
  listen("scroll", () => {
    // Somebody dragged the scroll bar: the title moved, and nothing above it grew.
    if (
      document.body.offsetHeight === height &&
      Math.abs(title.getBoundingClientRect().top - top) > 2
    )
      letGo();
  });
  loaded.then(() => {
    // The last part is laid out in the next frame, and may still change its size in the one after.
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        if (!visitor.signal.aborted) place();
        letGo();
      });
    });
  });
}
