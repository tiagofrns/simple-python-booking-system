const clock = document.getElementById("clock-text");
function showTime() {
  clock.textContent = new Date().toISOString().slice(11, 19) + " UTC";
}
showTime();
setInterval(showTime, 1000);

for (const form of document.querySelectorAll(".cancel")) {
  form.addEventListener("submit", event => {
    const name = form.closest("article").querySelector("strong").textContent;
    if (!window.confirm("Cancelar a reserva de " + name + "?")) event.preventDefault();
  });
}
