(function () {
  "use strict";
  var card = document.getElementById("flip");
  var faces = card.querySelectorAll(".flip-face");
  card.querySelectorAll("[data-flip]").forEach(function (button) {
    button.addEventListener("click", function () {
      var flipped = card.classList.toggle("is-flipped");
      // the hidden side must not take focus or be read out
      faces[0].inert = flipped;
      faces[1].inert = !flipped;
    });
  });
})();
