/*
 * How a module tells one that already imports it that something happened. Imports only go one
 * way: the static files' hashed names can't be worked out for modules that import each other.
 */
/** @type {Record<string, ((...args: any[]) => void)[]>} */
const handlers = {};

/** @param {string} name @param {(...args: any[]) => void} handler */
export function on(name, handler) {
  handlers[name] ??= [];
  handlers[name].push(handler);
}

/** @param {string} name @param {any[]} args */
export function emit(name, ...args) {
  (handlers[name] ?? []).forEach((handler) => {
    handler(...args);
  });
}
