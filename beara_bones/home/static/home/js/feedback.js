(() => {
  "use strict";

  const TOAST_CONTAINER_ID = "feedback-toast-container";

  function ensureToastContainer() {
    let container = document.getElementById(TOAST_CONTAINER_ID);
    if (container) return container;
    container = document.createElement("div");
    container.id = TOAST_CONTAINER_ID;
    container.className = "feedback-toast-container";
    container.setAttribute("aria-live", "polite");
    container.setAttribute("aria-atomic", "true");
    document.body.appendChild(container);
    return container;
  }

  function variantClass(variant) {
    if (variant === "success") return "toast--success";
    if (variant === "error" || variant === "danger") return "toast--danger";
    if (variant === "warning") return "toast--warning";
    return "toast--info";
  }

  function dismissToast(el) {
    if (!el.isConnected || el.classList.contains("is-leaving")) return;
    el.classList.add("is-leaving");
    // Remove after the exit transition (or straight away if motion is reduced).
    el.addEventListener("transitionend", () => el.remove(), { once: true });
    setTimeout(() => el.remove(), 400);
  }

  function showToast(message, options) {
    options = options || {};
    const variant = options.variant || "info";
    const duration = options.duration !== undefined ? options.duration : 5000;
    const container = ensureToastContainer();
    const el = document.createElement("div");
    el.className = `toast ${variantClass(variant)}`;
    el.setAttribute(
      "role",
      variant === "error" || variant === "danger" ? "alert" : "status",
    );
    el.innerHTML =
      '<div class="toast-body">' +
      escapeHtml(message) +
      "</div>" +
      '<button type="button" class="btn-close" aria-label="Close"></button>';
    el.querySelector(".btn-close").addEventListener("click", () => {
      dismissToast(el);
    });
    container.appendChild(el);
    if (duration > 0) {
      setTimeout(() => {
        dismissToast(el);
      }, duration);
    }
    return el;
  }

  function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
  }

  function showAlert(container, message, variant) {
    if (!container) return null;
    variant = variant || "info";
    const alert = document.createElement("div");
    alert.className = `alert alert-${variant} alert-dismissible`;
    alert.setAttribute("role", "alert");
    alert.innerHTML =
      escapeHtml(message) +
      '<button type="button" class="btn-close" data-dismiss="alert" aria-label="Close"></button>';
    container.appendChild(alert);
    return alert;
  }

  window.Feedback = {
    toast: showToast,
    alert: showAlert,
  };
})();
