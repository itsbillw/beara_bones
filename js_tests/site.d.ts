/*
 * What TypeScript can't see for itself when it checks the site's scripts (`npm run typecheck`):
 * the globals each page's base scripts set, and that page lookups here only ever find HTML elements.
 */

interface ToastOptions {
  variant?: "info" | "success" | "warning" | "error" | "danger";
  duration?: number; // milliseconds; 0 keeps it until dismissed
}

declare const Feedback: {
  toast(message: string, options?: ToastOptions): HTMLElement;
};

interface Window {
  Feedback: typeof Feedback;
  fdVisitor: AbortController; // aborted once the visitor has done something; only on a page opened by a link
}

interface ParentNode {
  querySelector(selectors: string): HTMLElement | null;
  querySelectorAll(selectors: string): NodeListOf<HTMLElement>;
}

interface Element {
  closest(selectors: string): HTMLElement | null;
}
