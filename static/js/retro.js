// Small UI helpers for Read The Room. Plain JS, no dependencies.
document.addEventListener("DOMContentLoaded", function () {
  // 1) Animate any confidence meter: <div class="meter-fill" data-fill="87">
  document.querySelectorAll(".meter-fill[data-fill]").forEach(function (el) {
    var pct = parseFloat(el.dataset.fill);
    if (isNaN(pct)) return;
    // next frame so the CSS transition actually plays
    requestAnimationFrame(function () {
      el.style.width = Math.max(0, Math.min(100, pct)) + "%";
    });
  });

  // 2) Live character counter: <textarea data-counter="#id"> + <span id="id">
  document.querySelectorAll("textarea[data-counter]").forEach(function (ta) {
    var out = document.querySelector(ta.dataset.counter);
    if (!out) return;
    var max = parseInt(ta.getAttribute("maxlength"), 10) || 0;
    function update() {
      out.textContent = ta.value.length + " / " + max;
      out.classList.toggle("is-near", max && ta.value.length > max * 0.9);
    }
    ta.addEventListener("input", update);
    update();
  });
});

// Answer forms: show "thinking" and block double-clicks while the AI runs.
// (We add a class instead of disabling the button, because a disabled submit
//  button would not send its value to the server.)
document.addEventListener("DOMContentLoaded", function () {
  document.querySelectorAll("form[data-busy]").forEach(function (form) {
    form.addEventListener("submit", function () {
      form.classList.add("is-busy");
      var note = document.querySelector(form.dataset.busy);
      if (note) note.hidden = false;
    });
  });
});
