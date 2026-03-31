function setActiveNav() {
  const path = window.location.pathname.replace(/\/+$/, "");
  const page = path.split("/").pop() || "index.html";
  const links = document.querySelectorAll(".nav-links a");
  for (const link of links) {
    const href = (link.getAttribute("href") || "").replace(/^\//, "");
    if (href === page) link.setAttribute("aria-current", "page");
  }
}

async function includePartials() {
  const placeholders = document.querySelectorAll("[data-include]");
  await Promise.all(
    [...placeholders].map(async (el) => {
      const file = el.getAttribute("data-include");
      if (!file) return;
      const res = await fetch(file, { cache: "no-cache" });
      el.innerHTML = await res.text();
    }),
  );
}

function wireNavToggle() {
  const toggle = document.querySelector(".nav-toggle");
  const links = document.querySelector(".nav-links");
  if (!toggle || !links) return;
  toggle.addEventListener("click", () => {
    const isOpen = links.classList.toggle("open");
    toggle.setAttribute("aria-expanded", isOpen ? "true" : "false");
  });
}

function setYear() {
  const yearEl = document.querySelector("[data-year]");
  if (yearEl) yearEl.textContent = String(new Date().getFullYear());
}

function wireGiveModal() {
  const modal = document.querySelector("[data-give-modal]");
  if (!modal) return;

  const open = () => {
    modal.hidden = false;
    document.body.style.overflow = "hidden";
    modal.querySelector(".btn-close")?.focus();
  };

  const close = () => {
    modal.hidden = true;
    document.body.style.overflow = "";
    document.querySelector("[data-give-open]")?.focus();
  };

  document.addEventListener("click", (e) => {
    const el = e.target?.closest?.("[data-give-open],[data-give-close]");
    if (!el) return;
    if (el.matches("[data-give-open]")) open();
    if (el.matches("[data-give-close]")) close();
  });

  window.addEventListener("keydown", (e) => {
    if (modal.hidden) return;
    if (e.key === "Escape") close();
  });
}

await includePartials();
wireNavToggle();
setActiveNav();
setYear();
wireGiveModal();
