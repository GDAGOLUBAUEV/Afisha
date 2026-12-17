
const searchInput = document.getElementById("searchInput");
const searchButton = document.getElementById("searchButton");
const sortSelect = document.getElementById("sortSelect");
const eventList = document.getElementById("eventList");
const categoryButtons = document.querySelectorAll(".category");

let selectedCategory = "all";

// Загрузка мероприятий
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

// Поиск и сортировка
searchButton.addEventListener("click", loadEvents);
searchInput.addEventListener("input", loadEvents);
sortSelect.addEventListener("change", loadEvents);

// Категории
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

// Авторизация
const authModal = document.getElementById("authModal");
const loginButton = document.getElementById("loginButton");
const registerButton = document.getElementById("registerButton");
const closeAuth = document.getElementById("closeAuth");

const loginForm = document.getElementById("loginForm");
const registerForm = document.getElementById("registerForm");

const authButtons = document.getElementById("authButtons");
const userPanel = document.getElementById("userPanel");
const userName = document.getElementById("userName");
const logoutButton = document.getElementById("logoutButton");

const adminPanel = document.getElementById("adminPanel");

// Отображение пользователя
function showUser(username, role) {
    authButtons.style.display = "none";
    userPanel.style.display = "flex";
    userName.textContent = username;

    if (role === "admin") {
        adminPanel.style.display = "block";
        loadAdminEvents();
    } else {
        adminPanel.style.display = "none";
    }
}

// Состояние при выходе
function hideUser() {
    userPanel.style.display = "none";
    authButtons.style.display = "flex";
    adminPanel.style.display = "none";
}

// Открытие входа
loginButton.addEventListener("click", () => {
    authModal.style.display = "flex";
    loginForm.style.display = "block";
    registerForm.style.display = "none";
});

// Открытие регистрации
registerButton.addEventListener("click", () => {
    authModal.style.display = "flex";
    loginForm.style.display = "none";
    registerForm.style.display = "block";
});

// Закрытие окна
closeAuth.addEventListener("click", () => {
    authModal.style.display = "none";
});

// Регистрация
registerForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const message = document.getElementById("registerMessage");

    try {
        const response = await fetch("/api/register", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                username: document.getElementById("registerUsername").value,
                email: document.getElementById("registerEmail").value,
                password: document.getElementById("registerPassword").value
            })
        });

        const result = await response.json();

        if (response.ok) {
            message.textContent = "Регистрация успешна! Теперь войдите.";
            registerForm.reset();
        } else {
            message.textContent = result.detail || "Ошибка регистрации";
        }

    } catch (error) {
        message.textContent = "Ошибка соединения с сервером";
        console.error(error);
    }
});

// Вход
loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const message = document.getElementById("loginMessage");

    try {
        const response = await fetch("/api/login", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                username: document.getElementById("loginUsername").value,
                password: document.getElementById("loginPassword").value
            })
        });

        const result = await response.json();

        if (response.ok) {
            showUser(result.username, result.role);
            authModal.style.display = "none";
            loginForm.reset();
            loadEvents();
        } else {
            message.textContent = result.detail || "Ошибка входа";
        }

    } catch (error) {
        message.textContent = "Ошибка соединения с сервером";
        console.error(error);
    }
});

// Проверка авторизации
async function checkUser() {
    try {
        const response = await fetch("/api/me");

        if (response.ok) {
            const user = await response.json();

            // ВАЖНО: передаём также роль пользователя
            showUser(user.username, user.role);
        } else {
            hideUser();
        }

    } catch (error) {
        console.error("Ошибка проверки пользователя:", error);
    }
}

// Выход
logoutButton.addEventListener("click", async () => {
    try {
        const response = await fetch("/api/logout", {
            method: "POST"
        });

        if (response.ok) {
            hideUser();
        }

    } catch (error) {
        console.error("Ошибка выхода:", error);
    }
});

// Добавление мероприятия
const eventForm = document.getElementById("eventForm");

eventForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const eventData = {
        title: document.getElementById("eventTitle").value,
        description: document.getElementById("eventDescription").value,
        event_date: document.getElementById("eventDate").value,
        city: document.getElementById("eventCity").value,
        venue: document.getElementById("eventVenue").value,
        price: document.getElementById("eventPrice").value,
        category: document.getElementById("eventCategory").value
    };

    const message = document.getElementById("adminMessage");

    try {
        const response = await fetch("/api/events", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(eventData)
        });

        const result = await response.json();

        if (response.ok) {
            message.textContent = "Мероприятие успешно добавлено!";
            eventForm.reset();
            loadEvents();
        } else {
            message.textContent = result.detail || "Ошибка добавления";
        }

    } catch (error) {
        message.textContent = "Не удалось связаться с сервером";
        console.error(error);
    }
});

// Запуск сайта
loadEvents();
checkUser();

// Загрузка списка мероприятий для администратора
async function loadAdminEvents() {
    const adminEventsList = document.getElementById("adminEventsList");

    if (!adminEventsList) return;

    try {
        const response = await fetch("/api/events");
        const events = await response.json();

        adminEventsList.innerHTML = "";

        if (events.length === 0) {
            adminEventsList.textContent = "Мероприятий пока нет.";
            return;
        }

        events.forEach(event => {
            const item = document.createElement("div");
            item.className = "admin-event-item";

            const title = document.createElement("strong");
            title.textContent = event.title;

            const buttons = document.createElement("div");

            const editButton = document.createElement("button");
            editButton.textContent = "Редактировать";
            editButton.addEventListener("click", () => editEvent(event));

            const deleteButton = document.createElement("button");
            deleteButton.textContent = "Удалить";
            deleteButton.addEventListener("click", () => deleteEvent(event.id));

            buttons.append(editButton, deleteButton);
            item.append(title, buttons);
            adminEventsList.appendChild(item);
        });

    } catch (error) {
        adminEventsList.textContent = "Ошибка загрузки мероприятий.";
        console.error(error);
    }
}


// Редактирование мероприятия
async function editEvent(event) {
    const title = prompt("Новое название:", event.title);
    if (title === null) return;

    const description = prompt("Новое описание:", event.description || "");
    if (description === null) return;

    const date = prompt(
        "Новая дата (например, 2027-02-20T18:00):",
        event.event_date.slice(0, 16)
    );
    if (date === null) return;

    const city = prompt("Город:", event.city);
    if (city === null) return;

    const venue = prompt("Место проведения:", event.venue || "");
    if (venue === null) return;

    const price = prompt("Цена:", event.price || "");
    if (price === null) return;

    const category = prompt("Категория:", event.category || "Музыка");
    if (category === null) return;

    try {
        const response = await fetch(`/api/events/${event.id}`, {
            method: "PUT",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                title,
                description,
                event_date: date,
                city,
                venue,
                price,
                category
            })
        });

        const result = await response.json();

        if (response.ok) {
            alert("Мероприятие успешно обновлено!");
            loadEvents();
            loadAdminEvents();
        } else {
            alert(result.detail || "Ошибка обновления");
        }
    } catch (error) {
        alert("Не удалось связаться с сервером");
        console.error(error);
    }
}

// Удаление мероприятия
async function deleteEvent(eventId) {
    const confirmed = confirm("Точно удалить это мероприятие?");

    if (!confirmed) return;

    try {
        const response = await fetch(`/api/events/${eventId}`, {
            method: "DELETE"
        });

        const result = await response.json();

        if (response.ok) {
            alert("Мероприятие успешно удалено!");
            loadEvents();
            loadAdminEvents();
        } else {
            alert(result.detail || "Ошибка удаления");
        }
    } catch (error) {
        alert("Не удалось связаться с сервером");
        console.error(error);
    }
}
