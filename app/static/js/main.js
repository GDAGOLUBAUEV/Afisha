const searchInput = document.getElementById("searchInput");
const searchButton = document.getElementById("searchButton");
const eventCards = document.querySelectorAll(".event-card");
const categoryButtons = document.querySelectorAll(".category");
const sortSelect = document.getElementById("sortSelect");

let selectedCategory = "all";

function filterEvents() {
    const searchText = searchInput.value.toLowerCase().trim();

    eventCards.forEach(card => {
        const eventText = card.textContent.toLowerCase();
        const eventCategory = card.querySelector(".event-category").textContent.trim();

        const matchesSearch = eventText.includes(searchText);
        const matchesCategory =
            selectedCategory === "all" ||
            eventCategory === selectedCategory;

        card.style.display =
            matchesSearch && matchesCategory ? "block" : "none";
    });
}

searchButton.addEventListener("click", filterEvents);
searchInput.addEventListener("input", filterEvents);

categoryButtons.forEach(button => {
    button.addEventListener("click", () => {
        selectedCategory = button.dataset.category;

        categoryButtons.forEach(btn => btn.classList.remove("active"));
        button.classList.add("active");

        filterEvents();
    });
});

// Сортировка мероприятий по дате

sortSelect.addEventListener("change", () => {
    const eventList = document.querySelector(".event-list");
    const cards = Array.from(eventCards);

    cards.sort((a, b) => {
        const dateA = parseInt(
            a.querySelector(".event-details span").textContent
        );
        const dateB = parseInt(
            b.querySelector(".event-details span").textContent
        );

        if (sortSelect.value === "date-asc") {
            return dateA - dateB;
        }

        if (sortSelect.value === "date-desc") {
            return dateB - dateA;
        }

        return 0;
    });

    cards.forEach(card => eventList.appendChild(card));
});