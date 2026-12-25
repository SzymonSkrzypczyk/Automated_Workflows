// The drag stays local so the imagery never travels through a Dash callback.
(() => {
  function move(hit, percentage) {
    const value = Math.max(0, Math.min(100, Math.round(percentage)));
    const stage = hit.closest(".stage");
    stage.style.setProperty("--split", value + "%");
    hit.setAttribute("aria-valuenow", value);
    const left = stage.querySelector('[data-tool="left"]');
    const right = stage.querySelector('[data-tool="right"]');
    hit.setAttribute("aria-valuetext", value + "% " + left.textContent + ", " + (100-value) + "% " + right.textContent);
  }
  function drag(e) {
    const box = e.target.getBoundingClientRect();
    move(e.target, (e.clientX - box.left) * 100 / box.width);
  }
  document.addEventListener("pointerdown", e => {
    if (!e.target.matches(".swipe-hit") || e.button !== 0) return;
    e.target.setPointerCapture(e.pointerId);
    drag(e);
  });
  document.addEventListener("pointermove", e => {
    if (e.target.matches(".swipe-hit") && e.target.hasPointerCapture(e.pointerId)) drag(e);
  });
  function close(viewer) {
    viewer.classList.remove("expanded");
    const button = viewer.querySelector('[data-tool="expand"]');
    button.setAttribute("aria-pressed","false");
    button.textContent = "Expand";
    document.querySelectorAll("[data-viewer-inert]").forEach(node => {
      node.inert = false;
      node.removeAttribute("data-viewer-inert");
    });
    button.focus();
  }
  window.addEventListener("popstate", () => {
    const expanded = document.querySelector(".viewer.expanded");
    if (expanded) close(expanded);
  });
  document.addEventListener("keydown", e => {
    const expanded = document.querySelector(".viewer.expanded");
    if (e.key === "Escape" && expanded) {
      close(expanded);
      return;
    }
    const hit = e.target;
    if (!hit.matches(".swipe-hit")) return;
    const pos = Number(hit.getAttribute("aria-valuenow"));
    const next = {Home:0, End:100, ArrowLeft:pos-5, ArrowDown:pos-5, ArrowRight:pos+5, ArrowUp:pos+5}[e.key];
    if (next !== undefined) {
      e.preventDefault();
      move(hit,next);
    }
  });
  document.addEventListener("click", e => {
    document.querySelectorAll(".scene-files[open]").forEach(menu => {
      if (!menu.contains(e.target)) menu.open = false;
    });
    const btn = e.target.closest("button[data-tool]");
    if (!btn) return;
    const box = btn.closest(".viewer");
    const hit = box.querySelector(".swipe-hit");
    const tool = btn.dataset.tool;
    if (tool === "infrared") {
      const active = btn.getAttribute("aria-pressed") !== "true";
      btn.setAttribute("aria-pressed",active);
      box.querySelectorAll("[data-natural]").forEach(img => {
        img.dataset.description ||= img.alt;
        img.alt = active ? img.dataset.description.replace("natural colour", "near-infrared false colour") : img.dataset.description;
        img.src = active ? img.dataset.infrared : img.dataset.natural;
      });
      if (!box.classList.contains("paired")) {
        box.querySelector('[data-tool="left"]').textContent = active ? "Infrared" : "Natural";
        if (+hit.getAttribute("aria-valuenow") === 0) move(hit,52);
      }
      move(hit,+hit.getAttribute("aria-valuenow"));
    } else if (tool === "expand") {
      if (box.classList.contains("expanded")) return close(box);
      box.classList.add("expanded");
      btn.setAttribute("aria-pressed","true");
      btn.textContent = "Close";
      for (let node = box; node !== document.body; node = node.parentElement) {
        for (const other of node.parentElement.children) {
          if (other !== node && !other.inert && other instanceof HTMLElement) {
            other.inert = true;
            other.dataset.viewerInert = "";
          }
        }
      }
      hit.focus();
    } else {
      move(hit, {left:100,right:0,reset:50}[tool]);
    }
  });
  document.addEventListener("error", e => {
    if (e.target.matches?.(".scene-photo")) e.target.closest(".stage")?.classList.add("failed");
  }, true);
})();
