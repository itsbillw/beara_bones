pdf.js v6.5.438 (pdfjs-dist on npm), Apache-2.0: see LICENSE.
legacy/build/pdf.min.mjs and legacy/build/pdf.worker.min.mjs, unmodified, renamed to
.js so any web server sends them with a JavaScript MIME type (module scripts require
one). The legacy build polyfills the newest JavaScript APIs (Map.getOrInsertComputed,
Math.sumPrecise, Float16Array...) that the modern build/ calls directly, so PDFs still
open on browsers a few versions old, such as an iPad no longer getting iOS updates.

wasm/ holds pdf.js's image and colour decoders, unmodified from the package's wasm/:
OpenJPEG (JPEG 2000 images), JBIG2 (black-and-white scans) and QCMS (ICC colour
profiles), each with its own licence file. pdf.js loads them from the `wasmUrl`
option, and falls back to the *_nowasm_fallback.js builds where WebAssembly is
not allowed. Without them those images are left blank. QuickJS (wasm/quickjs-*),
the renderer worker (pdf.renderer.min.mjs) and the sandbox are not used.
