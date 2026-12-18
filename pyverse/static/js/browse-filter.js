(() => {
  const input = document.querySelector("[data-pv-filter]");
  if (!input) return;
  const items = [...document.querySelectorAll("[data-pv-item]")];
  const groups = [...document.querySelectorAll("[data-pv-group]")];
  const empty = document.querySelector(".pv-empty");
  input.addEventListener("input", () => {
    const q = input.value.trim().toLowerCase();
    let shown = 0;
    for (const li of items) {
      const hit = !q || li.dataset.q.includes(q);
      li.hidden = !hit;
      if (hit) shown++;
    }
    for (const g of groups) g.hidden = !g.querySelector("[data-pv-item]:not([hidden])");
    empty.hidden = shown > 0;
  });
})();
