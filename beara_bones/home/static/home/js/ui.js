/*
 * Native UI behaviours (replaces Bootstrap's JS).
 *
 * Markup uses platform features directly:
 *   - Menus: <button popovertarget="m"> + <div class="dropdown-menu" id="m" popover>,
 *     placed with CSS anchor positioning.
 * This file adds a small fallback for browsers without that, plus a few behaviours
 * the platform doesn't provide.
 */
(() => {
  "use strict";

  /* ---------- Menus (popover) ---------- */
  const supportsAnchoring =
    window.CSS && CSS.supports?.("position-area: bottom");

  function invokerFor(popover) {
    return document.querySelector(
      `[popovertarget="${CSS.escape(popover.id)}"]`,
    );
  }

  document.addEventListener(
    "toggle",
    (event) => {
      const menu = event.target;
      if (!(menu instanceof HTMLElement) || !menu.matches(".dropdown-menu")) {
        return;
      }
      const invoker = invokerFor(menu);
      if (invoker) {
        invoker.setAttribute(
          "aria-expanded",
          String(event.newState === "open"),
        );
      }
      if (event.newState !== "open" || supportsAnchoring || !invoker) return;
      // Fallback placement under the invoking button.
      const rect = invoker.getBoundingClientRect();
      const alignEnd = menu.classList.contains("dropdown-menu-end");
      menu.style.position = "fixed";
      menu.style.margin = "0";
      menu.style.top = `${rect.bottom + 4}px`;
      if (alignEnd) {
        menu.style.left = "auto";
        menu.style.right = `${window.innerWidth - rect.right}px`;
      } else {
        menu.style.left = `${rect.left}px`;
        menu.style.right = "auto";
      }
    },
    true,
  );

  // Picking an item closes its menu.
  document.addEventListener("click", (event) => {
    const item = /** @type {HTMLInputElement} */ (event.target).closest(
      ".dropdown-item",
    );
    const menu = item?.closest("[popover]");
    if (menu?.matches(":popover-open")) menu.hidePopover();
  });

  /* ---------- Site header ---------- */
  // A border and shadow once the page has scrolled. (This file loads in <head>.)
  function initHeaderScroll() {
    const header = document.getElementById("site-header");
    if (!header) return;
    const onScroll = () =>
      header.classList.toggle("is-scrolled", window.scrollY > 4);
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initHeaderScroll);
  } else {
    initHeaderScroll();
  }

  // Mobile menu: the burger toggles it; Escape, a link, or growing to desktop closes it.
  function setNavOpen(toggle, open) {
    const nav = document.getElementById(toggle.getAttribute("aria-controls"));
    if (!nav) return;
    nav.classList.toggle("is-open", open);
    toggle.setAttribute("aria-expanded", String(open));
  }

  function openNavToggle() {
    return document.querySelector("[data-nav-toggle][aria-expanded='true']");
  }

  document.addEventListener("click", (event) => {
    const toggle = /** @type {HTMLInputElement} */ (event.target).closest(
      "[data-nav-toggle]",
    );
    if (toggle) {
      setNavOpen(toggle, toggle.getAttribute("aria-expanded") !== "true");
      return;
    }
    const open = openNavToggle();
    if (!open) return;
    const nav = document.getElementById(open.getAttribute("aria-controls"));
    const link = /** @type {HTMLInputElement} */ (event.target).closest(
      "a[href]",
    );
    // Close after following a link in the menu, or on a click outside it.
    if (
      (link && nav?.contains(link)) ||
      !(/** @type {HTMLInputElement} */ (event.target).closest(".site-header"))
    ) {
      setNavOpen(open, false);
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    const open = openNavToggle();
    if (open && !document.querySelector(":popover-open")) {
      setNavOpen(open, false);
      open.focus();
    }
  });

  window
    .matchMedia("(min-width: 768px)")
    .addEventListener("change", (event) => {
      const open = openNavToggle();
      if (event.matches && open) setNavOpen(open, false);
    });

  /* ---------- Cursor spotlight on .glow-card ---------- */
  document.addEventListener("pointermove", (event) => {
    const card = /** @type {HTMLInputElement} */ (event.target).closest?.(
      ".glow-card",
    );
    if (!card) return;
    const rect = card.getBoundingClientRect();
    card.style.setProperty("--mx", `${event.clientX - rect.left}px`);
    card.style.setProperty("--my", `${event.clientY - rect.top}px`);
  });

  /* ---------- Owner sign-in ---------- */
  // The football page rewrites its address in place, so the link takes the address as it stands when
  // it is used. pointerdown: every mouse button and touch; focusin: the keyboard; click: screen readers.
  for (const type of ["pointerdown", "focusin", "click"]) {
    document.addEventListener(type, (event) => {
      const link = /** @type {HTMLAnchorElement} */ (
        /** @type {Element} */ (event.target).closest?.("a.owner-sign-in")
      );
      if (!link) return;
      const url = new URL(link.href);
      url.searchParams.set(
        "next",
        window.location.pathname + window.location.search,
      );
      link.href = url.href;
    });
  }
})();
