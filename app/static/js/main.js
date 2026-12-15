const searchInput = document.getElementById("searchInput");
const searchButton = document.getElementById("searchButton");
const sortSelect = document.getElementById("sortSelect");
const eventList = document.getElementById("eventList");
const categoryButtons = document.querySelectorAll(".category");

let selectedCategory = "all";

async function loadEvents() {
    const params = new URLSearchParams({
        search: searchInput.value,
        sort: sortSelect.value,
        category: selectedCategory
    });

    try {
        const response = await fetch(`/api/events?${params}`);

        if (!response.ok) {
            throw new Error("Ошибка загрузки мероприятий");
        }

        const events = await response.json();

        eventList.innerHTML = "";

        if (events.length === 0) {
            eventList.innerHTML = "<p>Мероприятия не найдены.</p>";
            return;
        }

        events.forEach(event => {
            const card = document.createElement("article");
            card.className = "event-card";

            card.innerHTML = `
                <div class="event-image art">✦</div>
                <div class="event-info">
                    <span class="event-category">
                        ${event.category || "Без категории"}
                    </span>
                    <h3>${event.title}</h3>
                    <p>${event.description || ""}</p>
                    <div class="event-details">
                        <span>${new Date(event.event_date).toLocaleString("ru-RU")}</span>
                        <span>${event.city}</span>
                    </div>
                    <div class="event-extra">
                        <span>${event.venue || "Место уточняется"}</span>
                        <strong>${event.price || "Цена уточняется"}</strong>
                    </div>
                </div>
            `;

            eventList.appendChild(card);
        });

    } catch (error) {
        eventList.innerHTML = "<p>Не удалось загрузить мероприятия.</p>";
        console.error(error);
    }
}

searchButton.addEventListener("click", loadEvents);
searchInput.addEventListener("input", loadEvents);
sortSelect.addEventListener("change", loadEvents);

categoryButtons.forEach(button => {
    button.addEventListener("click", () => {
        selectedCategory = button.dataset.category;

        categoryButtons.forEach(btn => {
            btn.classList.remove("active");
        });

        button.classList.add("active");

        loadEvents();
    });
});

loadEvents();