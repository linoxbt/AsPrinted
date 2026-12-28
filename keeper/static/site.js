// Plays each drawing once, when it scrolls into view.
const watch = new IntersectionObserver((seen) => {
  for (const entry of seen) {
    if (!entry.isIntersecting) continue;
    entry.target.classList.add("seen");
    watch.unobserve(entry.target);
  }
}, { threshold: 0.35 });
for (const el of document.querySelectorAll("[data-reveal]")) watch.observe(el);
