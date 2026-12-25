(function () {
  "use strict";
  var answer = String(JSON.parse(document.getElementById("game-answer").textContent).value);
  var result = document.getElementById("game-result");
  function pick(value) {
    var right = String(value) === answer;
    result.textContent = right ? "Correct!" : "Not that one. Try again.";
    if (right) document.getElementById("game-solution").open = true;
  }
  document.querySelectorAll("[data-pick]").forEach(function (button) {
    button.addEventListener("click", function () { pick(button.dataset.pick); });
  });
  var form = document.getElementById("game-form");
  if (form) {
    form.addEventListener("submit", function (event) {
      event.preventDefault();
      pick(Number(document.getElementById("game-line").value));
    });
  }
})();
