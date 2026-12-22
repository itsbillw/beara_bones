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
  alert(
    container: HTMLElement | null,
    message: string,
    variant?: string,
  ): HTMLElement | null;
};

declare const UI: {
  icon(name: string, className?: string): string;
  setIcon(svg: Element | null, name: string): void;
};

interface Window {
  Feedback: typeof Feedback;
  UI: typeof UI;
  itsbillwTheme: Record<string, unknown>;
}

interface ParentNode {
  querySelector(selectors: string): HTMLElement | null;
  querySelectorAll(selectors: string): NodeListOf<HTMLElement>;
}

interface Element {
  closest(selectors: string): HTMLElement | null;
}
