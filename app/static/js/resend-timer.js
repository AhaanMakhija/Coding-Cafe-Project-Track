// Live countdown for "You can ask again in N seconds." on the check-your-email page.
//
// The server works out N when the page loads and still refuses an early resend
// itself, so this is only for the person waiting: the number ticks down every
// second and the "Send a new code" button switches on at 0, without a reload.
// Without JavaScript the page still works; the number just stays put.
(function () {
  const count = document.querySelector("[data-wait-seconds]");
  if (!count) return;
  const button = count.closest("form").querySelector("button[type=submit]");
  // Count to a fixed end time instead of subtracting 1 per tick: browsers slow
  // timers down in background tabs, and this way the number stays right anyway.
  const endsAt = Date.now() + Number(count.dataset.waitSeconds) * 1000;

  function tick() {
    const left = Math.ceil((endsAt - Date.now()) / 1000);
    if (left <= 0) {
      count.remove();
      button.disabled = false;
      return;
    }
    count.textContent = `You can ask again in ${left} second${left === 1 ? "" : "s"}.`;
    setTimeout(tick, 1000);
  }
  tick();
})();
