import { estateItems } from "./data/estate.js";

const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
const finePointer = window.matchMedia("(hover: hover) and (pointer: fine)");
const root = document.documentElement;

function normaliseHref(href) {
  if (!href) return "#";
  return href;
}

function isExternalHref(href) {
  return /^https?:\/\//i.test(href);
}

function estateStatusLabel(item) {
  if (item.status === "live") return item.type === "game" ? "Playable" : "Live";
  if (item.status === "not-yet-public") return "Not yet public";
  return item.status === "internal" ? "Studio workflow" : "In development";
}

function estateActionLabel(item) {
  if (!item.url) return "";
  if (item.type === "game") return item.status === "live" ? "Begin" : "Preview";
  return item.status === "live" ? "Open" : "Preview";
}

function renderEstatePlate(plate, item) {
  plate.dataset.status = item.status;
  plate.dataset.kind = item.type;

  const halo = document.createElement("span");
  halo.className = "ew-plate-halo";
  halo.setAttribute("aria-hidden", "true");

  const link = document.createElement("a");
  link.className = "ew-plate-link";
  link.href = normaliseHref(item.url);
  link.setAttribute("aria-label", `Open ${item.name}`);
  if (isExternalHref(item.url)) {
    link.target = "_blank";
    link.rel = "noopener noreferrer";
  }

  const media = document.createElement("div");
  media.className = "ew-plate-media";
  const frame = document.createElement("div");
  frame.className = "ew-plate-frame";
  const image = document.createElement("img");
  image.src = item.media.src;
  image.alt = item.media.alt ?? "";
  image.width = 1280;
  image.height = 720;
  image.loading = "lazy";
  image.decoding = "async";
  if (item.media.position) image.style.objectPosition = item.media.position;
  const sheen = document.createElement("span");
  sheen.className = "ew-plate-sheen";
  sheen.setAttribute("aria-hidden", "true");
  frame.append(image, sheen);
  media.append(frame);

  const meta = document.createElement("div");
  meta.className = "ew-plate-meta";
  const metaRow = document.createElement("div");
  metaRow.className = "ew-plate-meta-row";
  const kind = document.createElement("span");
  kind.className = "ew-mono ew-plate-kind";
  kind.textContent = item.type === "game" ? "Game" : item.type;
  const status = document.createElement("span");
  status.className = `ew-status ew-status-${item.status}`;
  status.textContent = `Status: ${estateStatusLabel(item)}`;
  metaRow.append(kind, status);

  const name = document.createElement("h3");
  name.className = "ew-plate-name";
  name.textContent = item.name;
  const blurb = document.createElement("p");
  blurb.className = "ew-plate-blurb";
  blurb.textContent = item.blurb;

  const footer = document.createElement("div");
  footer.className = "ew-plate-footer";
  const family = document.createElement("span");
  family.className = "ew-mono ew-plate-family";
  family.textContent = item.family;
  const action = document.createElement("span");
  action.className = "ew-plate-cta";
  action.append(`${estateActionLabel(item)} `);
  const arrow = document.createElement("span");
  arrow.className = "ew-cta-arrow";
  arrow.setAttribute("aria-hidden", "true");
  arrow.textContent = "→";
  action.append(arrow);
  footer.append(family, action);

  meta.append(metaRow, name, blurb, footer);
  plate.replaceChildren(halo, link, media, meta);
}

function renderEstatePlates() {
  document.querySelectorAll("[data-estate-item]").forEach((plate) => {
    const item = estateItems.find((candidate) => candidate.id === plate.dataset.estateItem);
    if (item) renderEstatePlate(plate, item);
  });
}

function applyTheme(theme) {
  const next = theme === "light" ? "light" : "dark";
  root.setAttribute("data-theme", next);
  try {
    localStorage.setItem("ew-theme", next);
  } catch {
    // The theme remains usable when the browser blocks storage.
  }

  const button = document.querySelector("[data-theme-toggle]");
  const icon = button?.querySelector(".ew-theme-toggle-icon");
  const label = button?.querySelector(".ew-theme-toggle-label");
  const themeColour = document.querySelector('meta[name="theme-color"]');

  if (button) {
    button.removeAttribute("aria-pressed");
    button.title = next === "light" ? "Switch to dark theme" : "Switch to light theme";
  }
  if (icon) icon.textContent = "";
  if (label) label.textContent = "Theme";
  if (themeColour) themeColour.setAttribute("content", next === "light" ? "#f7f3ec" : "#030305");
}

function setupThemeToggle() {
  let saved;
  try {
    saved = localStorage.getItem("ew-theme");
  } catch {
    // Fall back to the default theme when preferences cannot be read.
  }
  applyTheme(saved === "light" ? "light" : "dark");

  const button = document.querySelector("[data-theme-toggle]");
  if (!button) return;
  let transitionInFlight = false;

  button.addEventListener("click", async () => {
    if (transitionInFlight) return;

    const next = root.getAttribute("data-theme") === "light" ? "dark" : "light";

    if (!document.startViewTransition || reducedMotion.matches) {
      applyTheme(next);
      return;
    }

    const rect = button.getBoundingClientRect();
    const cx = rect.left + rect.width / 2;
    const cy = rect.top + rect.height / 2;
    const radius = Math.hypot(
      Math.max(cx, window.innerWidth - cx),
      Math.max(cy, window.innerHeight - cy),
    );

    transitionInFlight = true;
    button.setAttribute("aria-busy", "true");

    try {
      const transition = document.startViewTransition(() => applyTheme(next));
      await transition.ready;
      root.animate(
        [
          { clipPath: `circle(0 at ${cx}px ${cy}px)` },
          { clipPath: `circle(${radius}px at ${cx}px ${cy}px)` },
        ],
        {
          duration: 700,
          easing: "cubic-bezier(.2,.7,.2,1)",
          pseudoElement: "::view-transition-new(root)",
        },
      );
      await transition.finished;
    } catch {
      applyTheme(next);
    } finally {
      transitionInFlight = false;
      button.removeAttribute("aria-busy");
    }
  });
}

function setupSplitHeading() {
  const heading = document.querySelector("[data-split-heading]");
  if (!heading) return;

  const accessibleLabel = heading.textContent.replace(/\s+/g, " ").trim();
  if (accessibleLabel && !heading.hasAttribute("aria-label")) {
    heading.setAttribute("aria-label", accessibleLabel);
  }

  const nodes = Array.from(heading.childNodes);
  heading.textContent = "";
  heading.classList.add("ew-split");

  let charIndex = 0;

  const appendWord = (word, isEmphasis) => {
    if (!word) return;
    if (/^\s+$/.test(word)) {
      const space = document.createElement("span");
      space.className = "ew-split-space";
      space.textContent = " ";
      space.setAttribute("aria-hidden", "true");
      heading.append(space);
      return;
    }

    const wordSpan = document.createElement("span");
    wordSpan.className = `ew-split-word${isEmphasis ? " ew-split-em" : ""}`;
    wordSpan.setAttribute("aria-hidden", "true");

    for (const char of Array.from(word)) {
      const charSpan = document.createElement("span");
      charSpan.className = "ew-split-char";
      charSpan.style.setProperty("--ci", String(charIndex));
      charSpan.textContent = char;
      charSpan.setAttribute("aria-hidden", "true");
      wordSpan.append(charSpan);
      charIndex += 1;
    }

    heading.append(wordSpan);
  };

  for (const node of nodes) {
    if (node.nodeType === Node.TEXT_NODE) {
      String(node.textContent).split(/(\s+)/).forEach((part) => appendWord(part, false));
    } else if (node instanceof HTMLElement && node.tagName.toLowerCase() === "em") {
      String(node.textContent).split(/(\s+)/).forEach((part) => appendWord(part, true));
    }
  }
}

function setupPointerEffects() {
  if (reducedMotion.matches || !finePointer.matches) return;

  let raf = 0;
  let mx = 0.5;
  let my = 0.5;
  let tx = 0.5;
  let ty = 0.5;

  const tick = () => {
    mx += (tx - mx) * 0.18;
    my += (ty - my) * 0.18;
    root.style.setProperty("--mx", `${(mx * 100).toFixed(2)}%`);
    root.style.setProperty("--my", `${(my * 100).toFixed(2)}%`);
    root.style.setProperty("--cursor-x", `${Math.round(tx * window.innerWidth)}px`);
    root.style.setProperty("--cursor-y", `${Math.round(ty * window.innerHeight)}px`);

    if (Math.abs(tx - mx) > 0.001 || Math.abs(ty - my) > 0.001) {
      raf = requestAnimationFrame(tick);
    } else {
      raf = 0;
    }
  };

  window.addEventListener("pointermove", (event) => {
    tx = event.clientX / window.innerWidth;
    ty = event.clientY / window.innerHeight;
    if (!raf) raf = requestAnimationFrame(tick);
  }, { passive: true });
}

function setupScrollProgress() {
  let raf = 0;
  const update = () => {
    const max = document.documentElement.scrollHeight - window.innerHeight || 1;
    const progress = Math.min(1, Math.max(0, window.scrollY / max));
    root.style.setProperty("--scroll", progress.toFixed(4));
    root.style.setProperty("--scrolly", `${window.scrollY}px`);
    raf = 0;
  };

  update();
  window.addEventListener("scroll", () => {
    if (!raf) raf = requestAnimationFrame(update);
  }, { passive: true });
  window.addEventListener("resize", update);
}

function setupMagnetics() {
  if (reducedMotion.matches || !finePointer.matches) return;

  const elements = Array.from(document.querySelectorAll(".ew-magnet"));
  if (!elements.length) return;

  let raf = 0;

  window.addEventListener("pointermove", (event) => {
    cancelAnimationFrame(raf);
    raf = requestAnimationFrame(() => {
      for (const element of elements) {
        const rect = element.getBoundingClientRect();
        const cx = rect.left + rect.width / 2;
        const cy = rect.top + rect.height / 2;
        const dx = event.clientX - cx;
        const dy = event.clientY - cy;
        const distance = Math.hypot(dx, dy);
        const range = 140;

        if (distance < range) {
          const force = (1 - distance / range) * 0.35;
          element.style.setProperty("--magnet-x", `${(dx * force).toFixed(1)}px`);
          element.style.setProperty("--magnet-y", `${(dy * force).toFixed(1)}px`);
        } else {
          element.style.setProperty("--magnet-x", "0px");
          element.style.setProperty("--magnet-y", "0px");
        }
      }
    });
  }, { passive: true });
}

function setupPlateTilt() {
  if (reducedMotion.matches || !finePointer.matches) return;

  document.querySelectorAll(".ew-plate").forEach((plate) => {
    let raf = 0;

    plate.addEventListener("pointermove", (event) => {
      const rect = plate.getBoundingClientRect();
      const x = (event.clientX - rect.left) / rect.width - 0.5;
      const y = (event.clientY - rect.top) / rect.height - 0.5;

      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        plate.style.setProperty("--rx", `${(-y * 8).toFixed(2)}deg`);
        plate.style.setProperty("--ry", `${(x * 10).toFixed(2)}deg`);
        plate.style.setProperty("--px", `${(x * 14).toFixed(1)}px`);
        plate.style.setProperty("--py", `${(y * 14).toFixed(1)}px`);
        plate.style.setProperty("--gx", `${((x + 0.5) * 100).toFixed(1)}%`);
        plate.style.setProperty("--gy", `${((y + 0.5) * 100).toFixed(1)}%`);
      });
    }, { passive: true });

    plate.addEventListener("pointerleave", () => {
      cancelAnimationFrame(raf);
      plate.style.setProperty("--rx", "0deg");
      plate.style.setProperty("--ry", "0deg");
      plate.style.setProperty("--px", "0px");
      plate.style.setProperty("--py", "0px");
      plate.style.setProperty("--gx", "50%");
      plate.style.setProperty("--gy", "50%");
    });
  });
}

function boot() {
  renderEstatePlates();
  setupThemeToggle();
  setupSplitHeading();
  setupPointerEffects();
  setupScrollProgress();
  setupMagnetics();
  setupPlateTilt();
}

boot();
