// Measure the stationary article. Only its inner ticket moves.
function enableTicketMotion(cards) {
  const allowed = matchMedia("(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)");
  let active = null;
  let frame = 0;
  let x = 0;
  let y = 0;

  let pressed = null;
  function release() {
    pressed?.removeAttribute("data-pressed");
    pressed = null;
  }
  cards.addEventListener("pointerdown", (event) => {
    if (!event.isPrimary || event.pointerType === "mouse") return;
    release();
    pressed = event.target.closest(".card");
    if (pressed) pressed.dataset.pressed = "";
  });
  for (const type of ["pointerup", "pointercancel", "lostpointercapture"]) {
    cards.addEventListener(type, release);
  }
  window.addEventListener("blur", release);

  function reset() {
    cancelAnimationFrame(frame);
    frame = 0;
    if (!active) return;
    active.removeAttribute("data-tracking");
    active.style.removeProperty("--pitch");
    active.style.removeProperty("--roll");
    active = null;
  }

  function update() {
    frame = 0;
    if (!active?.isConnected) return reset();
    const box = active.getBoundingClientRect();
    const relative = (point, start, size) => Math.max(-1, Math.min(1, 2 * (point - start) / size - 1));
    active.style.setProperty("--pitch", (-2 * relative(y, box.top, box.height)).toFixed(2) + "deg");
    active.style.setProperty("--roll", (2 * relative(x, box.left, box.width)).toFixed(2) + "deg");
    active.dataset.tracking = "";
  }

  cards.addEventListener("pointermove", (event) => {
    if (!allowed.matches || event.pointerType !== "mouse") return;
    const card = event.target.closest(".card");
    if (card !== active) reset();
    if (!card) return;
    active = card;
    x = event.clientX;
    y = event.clientY;
    if (!frame) frame = requestAnimationFrame(update);
  });
  cards.addEventListener("pointerout", (event) => {
    if (active && !active.contains(event.relatedTarget)) reset();
  });
  cards.addEventListener("pointercancel", reset);
  window.addEventListener("blur", reset);
  allowed.addEventListener("change", reset);
}

const ticketList = document.querySelector("#cards");
if (ticketList) enableTicketMotion(ticketList);
