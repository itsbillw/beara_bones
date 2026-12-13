/*
 * Landing page interactions: rotating tagline, cursor glow, mascot, easter egg.
 * Everything here is decorative; the page works without it.
 */
(function () {
  "use strict";

  const reduceMotion = window.matchMedia(
    "(prefers-reduced-motion: reduce)",
  ).matches;

  /* ---------- Rotating word in the hero ---------- */
  function initRotator() {
    const el = document.querySelector(".hero-rotator");
    if (!el || reduceMotion) return;
    let words;
    try {
      words = JSON.parse(el.dataset.words || "[]");
    } catch {
      return;
    }
    if (words.length < 2) return;
    let index = 0;
    setInterval(() => {
      if (document.hidden) return;
      el.classList.add("is-leaving");
      setTimeout(() => {
        index = (index + 1) % words.length;
        el.textContent = words[index];
        el.classList.remove("is-leaving");
        el.classList.add("is-entering");
        // Force a reflow so the entering state applies before transitioning out of it.
        void el.offsetWidth;
        el.classList.remove("is-entering");
      }, 250);
    }, 2600);
  }

  /* ---------- Cursor spotlight on cards ---------- */
  function initGlow() {
    document.addEventListener("pointermove", (event) => {
      const card = event.target.closest && event.target.closest(".glow-card");
      if (!card) return;
      const rect = card.getBoundingClientRect();
      card.style.setProperty("--mx", `${event.clientX - rect.left}px`);
      card.style.setProperty("--my", `${event.clientY - rect.top}px`);
    });
  }

  /* ---------- Confetti (tiny, dependency-free) ---------- */
  function confetti() {
    if (reduceMotion) return;
    const canvas = document.createElement("canvas");
    canvas.className = "confetti-canvas";
    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;
    document.body.appendChild(canvas);
    const ctx = canvas.getContext("2d");
    const colors = ["#5ba3a6", "#ffc94d", "#ff7a59", "#a78bfa", "#5ee0b5"];
    const pieces = Array.from({ length: 160 }, () => ({
      x: canvas.width / 2 + (Math.random() - 0.5) * 120,
      y: canvas.height * 0.35,
      vx: (Math.random() - 0.5) * 16,
      vy: Math.random() * -14 - 4,
      size: Math.random() * 7 + 4,
      rotation: Math.random() * Math.PI,
      spin: (Math.random() - 0.5) * 0.3,
      color: colors[Math.floor(Math.random() * colors.length)],
    }));
    const start = performance.now();
    function frame(now) {
      const elapsed = now - start;
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      for (const p of pieces) {
        p.vy += 0.35;
        p.vx *= 0.99;
        p.x += p.vx;
        p.y += p.vy;
        p.rotation += p.spin;
        ctx.save();
        ctx.globalAlpha = Math.max(0, 1 - elapsed / 3200);
        ctx.translate(p.x, p.y);
        ctx.rotate(p.rotation);
        ctx.fillStyle = p.color;
        ctx.fillRect(-p.size / 2, -p.size / 4, p.size, p.size / 2);
        ctx.restore();
      }
      if (elapsed < 3200) {
        requestAnimationFrame(frame);
      } else {
        canvas.remove();
      }
    }
    requestAnimationFrame(frame);
  }

  let secretFound = false;
  function revealSecret() {
    confetti();
    if (secretFound) return;
    secretFound = true;
    if (window.Feedback && window.Feedback.toast) {
      const toast = window.Feedback.toast("You found the secret! 🎉", {
        variant: "success",
        duration: 9000,
      });
      const body = toast && toast.querySelector(".toast-body");
      if (body) {
        const link = document.createElement("a");
        link.href = "/if-";
        link.className = "link-light fw-semibold ms-1";
        link.textContent = "Here's a poem I like →";
        body.appendChild(link);
      }
    }
  }

  /* ---------- Mascot ---------- */
  function initMascot() {
    const mascot = document.getElementById("mascot");
    const bubble = document.getElementById("mascot-bubble");
    if (!mascot || !bubble) return;
    const lines = [
      "Hi there!",
      "Hey, that tickles!",
      "I'm running on a Pi 🍓",
      "Got any data? 📊",
      "Okay okay… one more!",
    ];
    let clicks = 0;
    let talkTimer;
    mascot.addEventListener("click", () => {
      clicks += 1;
      bubble.textContent = lines[Math.min(clicks, lines.length - 1)];
      mascot.classList.remove("is-wiggling");
      void mascot.offsetWidth;
      mascot.classList.add("is-wiggling", "is-talking");
      clearTimeout(talkTimer);
      talkTimer = setTimeout(() => mascot.classList.remove("is-talking"), 2200);
      if (clicks === 5) revealSecret();
    });
  }

  /* ---------- Konami code ---------- */
  function initKonami() {
    const code = [
      "ArrowUp",
      "ArrowUp",
      "ArrowDown",
      "ArrowDown",
      "ArrowLeft",
      "ArrowRight",
      "ArrowLeft",
      "ArrowRight",
      "b",
      "a",
    ];
    let position = 0;
    document.addEventListener("keydown", (event) => {
      const key = event.key.length === 1 ? event.key.toLowerCase() : event.key;
      if (key === code[position]) {
        position += 1;
        if (position === code.length) {
          position = 0;
          revealSecret();
        }
      } else {
        position = key === code[0] ? 1 : 0;
      }
    });
  }

  initRotator();
  initGlow();
  initMascot();
  initKonami();
})();
