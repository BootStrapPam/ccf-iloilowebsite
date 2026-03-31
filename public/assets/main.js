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

await includePartials();
wireNavToggle();
setActiveNav();
setYear();

