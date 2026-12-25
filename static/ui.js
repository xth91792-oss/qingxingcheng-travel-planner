(() => {
  document.addEventListener("click", (event) => {
    if (event.target.closest("[data-print]")) window.print();
  });
  document.addEventListener("change", (event) => {
    const element = event.target;
    if (!(element instanceof HTMLSelectElement)) return;
    if (element.hasAttribute("data-change-city")) {
      window.location.href = "/plans/new?city=" + encodeURIComponent(element.value);
    }
    if (element.hasAttribute("data-sync-start")) {
      const start = element.form?.elements.start_time;
      if (start && element.selectedOptions[0]?.dataset.start) {
        start.value = element.selectedOptions[0].dataset.start;
      }
    }
  });
  document.addEventListener("submit", (event) => {
    const message = event.submitter?.dataset.confirm || event.target.dataset.confirm;
    if (message && !window.confirm(message)) event.preventDefault();
  });
})();
