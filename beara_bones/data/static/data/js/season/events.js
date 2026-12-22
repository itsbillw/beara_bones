/*
 * How a module tells one that already imports it that something happened. Imports only go one
 * way: the static files' hashed names can't be worked out for modules that import each other.
 */
var handlers = {};

export function on(name, handler) {
  (handlers[name] ??= []).push(handler);
}

export function emit(name, ...args) {
  (handlers[name] ?? []).forEach(function (handler) {
    handler(...args);
  });
}
