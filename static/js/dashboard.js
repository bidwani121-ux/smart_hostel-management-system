document.addEventListener("DOMContentLoaded", () => {
  const filterButtons = document.querySelectorAll("[data-fee-filter]");
  const chartRows = document.querySelectorAll("[data-fee-category]");

  filterButtons.forEach((button) => {
    button.addEventListener("click", () => {
      const selectedCategory = button.dataset.feeFilter;

      filterButtons.forEach((filterButton) => {
        const isSelected = filterButton === button;
        filterButton.classList.toggle("is-active", isSelected);
        filterButton.setAttribute("aria-pressed", String(isSelected));
      });

      chartRows.forEach((row) => {
        row.hidden =
          selectedCategory !== "all" &&
          row.dataset.feeCategory !== selectedCategory;
      });
    });
  });
});
