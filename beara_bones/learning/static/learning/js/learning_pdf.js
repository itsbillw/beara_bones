/**
 * PDF.js viewer with toolbar, lazy rendering, and progress saving.
 */

export function initPdfViewer(options) {
  const {
    url,
    containerId,
    initialPage = 1,
    progressUrl,
    csrfToken,
    pdfjsUrl,
    workerUrl,
    wasmUrl,
  } = options;

  const container = document.getElementById(containerId);
  const pageInput = /** @type {HTMLInputElement} */ (
    document.getElementById("pdf-page-input")
  );
  const pageCountEl = document.getElementById("pdf-page-count");
  if (!container) return;

  let pdfDoc = null;
  let currentPage = initialPage;
  let scale = 1.25;
  let fitMode = null;
  let saveTimer = null;

  async function loadPdf() {
    // pdf.js is self-hosted (learning/vendor/pdfjs); URLs come from {% static %}.
    const mod = await import(pdfjsUrl);
    mod.GlobalWorkerOptions.workerSrc = workerUrl;
    // wasmUrl: the folder of image decoders (JPEG 2000, JBIG2, ICC colour).
    pdfDoc = await mod.getDocument({ url, wasmUrl }).promise;
    if (pageCountEl) pageCountEl.textContent = `/ ${pdfDoc.numPages}`;
    if (pageInput) {
      pageInput.max = String(pdfDoc.numPages);
      pageInput.value = String(Math.min(currentPage, pdfDoc.numPages));
    }
    await renderPage(currentPage);
  }

  async function renderPage(num) {
    if (!pdfDoc) return;
    currentPage = Math.max(1, Math.min(num, pdfDoc.numPages));
    if (pageInput) pageInput.value = String(currentPage);

    const page = await pdfDoc.getPage(currentPage);
    let viewport;
    if (fitMode === "width") {
      const base = page.getViewport({ scale: 1 });
      scale = container.clientWidth / base.width;
      viewport = page.getViewport({ scale });
    } else if (fitMode === "page") {
      const base = page.getViewport({ scale: 1 });
      scale = Math.min(
        container.clientWidth / base.width,
        container.clientHeight / base.height,
      );
      viewport = page.getViewport({ scale });
    } else {
      viewport = page.getViewport({ scale });
    }

    container.innerHTML = "";
    const canvas = document.createElement("canvas");
    canvas.className = "learning-pdf-page";
    canvas.height = viewport.height;
    canvas.width = viewport.width;
    container.appendChild(canvas);
    await page.render({ canvas, viewport }).promise;
    scheduleSave();
  }

  function scheduleSave() {
    if (!progressUrl) return;
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => {
      const body = new FormData();
      body.append("page", String(currentPage));
      fetch(progressUrl, {
        method: "POST",
        headers: { "X-CSRFToken": csrfToken },
        body,
      });
    }, 500);
  }

  document
    .getElementById("pdf-prev")
    ?.addEventListener("click", () => renderPage(currentPage - 1));
  document
    .getElementById("pdf-next")
    ?.addEventListener("click", () => renderPage(currentPage + 1));
  pageInput?.addEventListener("change", () =>
    renderPage(parseInt(pageInput.value, 10) || 1),
  );
  document.getElementById("pdf-zoom-in")?.addEventListener("click", () => {
    fitMode = null;
    scale *= 1.2;
    renderPage(currentPage);
  });
  document.getElementById("pdf-zoom-out")?.addEventListener("click", () => {
    fitMode = null;
    scale /= 1.2;
    renderPage(currentPage);
  });
  document.getElementById("pdf-fit-width")?.addEventListener("click", () => {
    fitMode = "width";
    renderPage(currentPage);
  });
  document.getElementById("pdf-fit-page")?.addEventListener("click", () => {
    fitMode = "page";
    renderPage(currentPage);
  });
  document.getElementById("pdf-fullscreen")?.addEventListener("click", () => {
    container.requestFullscreen?.();
  });

  container.addEventListener("keydown", (e) => {
    if (e.key === "ArrowRight" || e.key === "j") renderPage(currentPage + 1);
    if (e.key === "ArrowLeft" || e.key === "k") renderPage(currentPage - 1);
  });

  loadPdf();
}
