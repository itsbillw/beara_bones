/*
 * Native UI behaviours (replaces Bootstrap's JS).
 *
 * Markup uses platform features directly:
 *   - Modals: <dialog class="modal" id="x"> opened/closed by
 *     <button commandfor="x" command="show-modal|close"> (Invoker Commands).
 *   - Menus: <button popovertarget="m"> + <ul class="dropdown-menu" id="m" popover>,
 *     placed with CSS anchor positioning.
 * This file adds small fallbacks for browsers without those features, plus a few
 * behaviours the platform doesn't provide.
 */
(() => {
  "use strict";

  /* ---------- Icons (SVG sprite; see home/templatetags/icons.py) ---------- */
  const spriteUrl = document.documentElement.dataset.iconSprite || "";

  /** Markup for a decorative icon, e.g. UI.icon("star-fill"). */
  function icon(name, className) {
    const classes = `bi bi-${name}${className ? ` ${className}` : ""}`;
    return (
      `<svg class="${classes}" width="1em" height="1em" aria-hidden="true" focusable="false">` +
      `<use href="${spriteUrl}#${name}"></use></svg>`
    );
  }

  /** Swap the glyph of an icon rendered by {% icon %} or UI.icon(). */
  function setIcon(svg, name) {
    if (!svg) return;
    for (const cls of [...svg.classList]) {
      if (cls.startsWith("bi-")) svg.classList.remove(cls);
    }
    svg.classList.add(`bi-${name}`);
    svg.querySelector("use")?.setAttribute("href", `${spriteUrl}#${name}`);
  }

  window.UI = { icon, setIcon };

  /* ---------- Invoker Commands fallback (commandfor / command) ---------- */
  const supportsCommands =
    typeof HTMLButtonElement !== "undefined" &&
    "command" in HTMLButtonElement.prototype;

  if (!supportsCommands) {
    document.addEventListener("click", (event) => {
      const button = /** @type {HTMLInputElement} */ (event.target).closest(
        "button[commandfor][command]",
      );
      if (!button) return;
      const target = /** @type {HTMLDialogElement} */ (
        document.getElementById(button.getAttribute("commandfor"))
      );
      if (!target) return;
      const command = button.getAttribute("command");
      if (command === "show-modal" && target.showModal) target.showModal();
      else if (command === "close" && target.close) target.close();
      else if (command === "toggle-popover" && target.togglePopover) {
        target.togglePopover();
      }
    });
  }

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

  // Picking an item closes its menu (e.g. "Upload files" opens a file picker).
  document.addEventListener("click", (event) => {
    const item = /** @type {HTMLInputElement} */ (event.target).closest(
      ".dropdown-item",
    );
    const menu = item?.closest("[popover]");
    if (menu?.matches(":popover-open")) menu.hidePopover();
  });

  /* ---------- Dialogs ---------- */
  // Focus the first field when a dialog opens (the browser would pick the × button).
  function focusFirstField(dialog) {
    if (dialog.querySelector("[autofocus]")) return;
    const field = dialog.querySelector(
      "input:not([type=hidden]):not([disabled]), textarea:not([disabled]), select:not([disabled])",
    );
    if (field) field.focus();
  }

  document.addEventListener(
    "toggle",
    (event) => {
      const dialog = event.target;
      if (dialog instanceof HTMLDialogElement && event.newState === "open") {
        focusFirstField(dialog);
      }
    },
    true,
  );

  // Clicking the backdrop (the dialog element itself, outside its content) closes it.
  document.addEventListener("click", (event) => {
    const dialog = event.target;
    if (dialog instanceof HTMLDialogElement && dialog.matches(".modal[open]")) {
      dialog.close();
    }
  });

  // <form data-close-dialog-on-success hx-post=...> closes its dialog after a successful request.
  document.addEventListener("htmx:afterRequest", (event) => {
    const form = /** @type {HTMLInputElement} */ (event.target).closest?.(
      "[data-close-dialog-on-success]",
    );
    if (!form || !(/** @type {CustomEvent} */ (event).detail.successful))
      return;
    const dialog = /** @type {HTMLDialogElement} */ (form.closest("dialog"));
    if (dialog) dialog.close();
  });

  /* ---------- Confirmations ---------- */
  // <form data-confirm="Delete this?"> asks before submitting (no inline onsubmit, for the CSP).
  document.addEventListener(
    "submit",
    (event) => {
      const form = /** @type {HTMLInputElement} */ (event.target).closest?.(
        "form[data-confirm]",
      );
      if (form && !window.confirm(form.dataset.confirm)) {
        event.preventDefault();
        event.stopImmediatePropagation();
      }
    },
    true,
  );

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

  /* ---------- Dismissable alerts ---------- */
  document.addEventListener("click", (event) => {
    const button = /** @type {HTMLInputElement} */ (event.target).closest(
      "[data-dismiss='alert']",
    );
    if (button) button.closest(".alert")?.remove();
  });

  /* ---------- Wikilink previews ---------- */
  let preview = null;

  function showPreview(link) {
    const text = link.dataset.preview;
    if (!text) return;
    if (!preview) {
      preview = document.createElement("div");
      preview.className = "wikilink-preview";
      preview.setAttribute("role", "tooltip");
      preview.id = "wikilink-preview";
      document.body.appendChild(preview);
    }
    preview.textContent = text;
    preview.hidden = false;
    const rect = link.getBoundingClientRect();
    const width = Math.min(320, window.innerWidth - 16);
    preview.style.maxWidth = `${width}px`;
    preview.style.left = `${Math.max(8, Math.min(rect.left, window.innerWidth - width - 8))}px`;
    preview.style.top = `${rect.bottom + window.scrollY + 6}px`;
    link.setAttribute("aria-describedby", preview.id);
  }

  function hidePreview(link) {
    if (preview) preview.hidden = true;
    if (link) link.removeAttribute("aria-describedby");
  }

  for (const [show, hide] of [
    ["mouseover", "mouseout"],
    ["focusin", "focusout"],
  ]) {
    document.addEventListener(show, (event) => {
      const link = /** @type {HTMLInputElement} */ (event.target).closest?.(
        ".wikilink[data-preview]",
      );
      if (link) showPreview(link);
    });
    document.addEventListener(hide, (event) => {
      const link = /** @type {HTMLInputElement} */ (event.target).closest?.(
        ".wikilink[data-preview]",
      );
      if (link) hidePreview(link);
    });
  }
})();
