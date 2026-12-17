const searchInput = document.getElementById("searchInput");
const searchButton = document.getElementById("searchButton");
const sortSelect = document.getElementById("sortSelect");
const eventList = document.getElementById("eventList");
const categoryButtons = document.querySelectorAll(".category");

let selectedCategory = "all";

function formatEventDate(value) {
    return new Date(value).toLocaleString("ru-RU", {
        dateStyle: "medium",
        timeStyle: "short"
    });
}

function createEventImage(imageUrl, title) {
    const wrapper = document.createElement("div");
    wrapper.className = "event-image";

    if (imageUrl) {
        const image = document.createElement("img");
        image.src = imageUrl;
        image.alt = title;
        image.loading = "lazy";
        image.referrerPolicy = "no-referrer";
        image.addEventListener("error", () => {
            wrapper.classList.add("event-image-placeholder");
            image.remove();
            wrapper.textContent = "✦";
        });
        wrapper.appendChild(image);
    } else {
        wrapper.classList.add("event-image-placeholder");
        wrapper.textContent = "✦";
    }

    return wrapper;
}

function createEventCard(event) {
    const card = document.createElement("a");
    card.className = "event-card";
    card.href = `/events/${event.id}`;

    card.appendChild(createEventImage(event.image_url, event.title));

    const info = document.createElement("div");
    info.className = "event-info";

    const category = document.createElement("span");
    category.className = "event-category";
    category.textContent = event.category || "Без категории";

    const title = document.createElement("h3");
    title.textContent = event.title;

    const description = document.createElement("p");
    description.textContent = event.description || "Описание отсутствует.";

    const details = document.createElement("div");
    details.className = "event-details";

    const date = document.createElement("span");
    date.textContent = formatEventDate(event.event_date);

    const city = document.createElement("span");
    city.textContent = event.city || "Город не указан";

    details.append(date, city);

    const extra = document.createElement("div");
    extra.className = "event-extra";

    const venue = document.createElement("span");
    venue.textContent = event.venue || "Место уточняется";

    const price = document.createElement("strong");
    price.textContent = event.price || "Цена уточняется";

    extra.append(venue, price);
    info.append(category, title, description, details, extra);
    card.appendChild(info);

    return card;
}

async function loadEvents() {
    const params = new URLSearchParams({
        search: searchInput.value.trim(),
        sort: sortSelect.value,
        category: selectedCategory
    });

    eventList.innerHTML = "<p>Загрузка мероприятий...</p>";

    try {
        const response = await fetch(`/api/events?${params}`);

        if (!response.ok) {
            throw new Error("Ошибка загрузки мероприятий");
        }

        const events = await response.json();
        eventList.innerHTML = "";

        if (events.length === 0) {
            eventList.textContent = "Мероприятия не найдены.";
            return;
        }

        events.forEach(event => {
            eventList.appendChild(createEventCard(event));
        });
    } catch (error) {
        eventList.textContent = "Не удалось загрузить мероприятия.";
        console.error(error);
    }
}

searchButton.addEventListener("click", loadEvents);
searchInput.addEventListener("input", loadEvents);
sortSelect.addEventListener("change", loadEvents);

categoryButtons.forEach(button => {
    button.addEventListener("click", () => {
        selectedCategory = button.dataset.category;

        categoryButtons.forEach(item => item.classList.remove("active"));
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
const eventForm = document.getElementById("eventForm");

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

function hideUser() {
    userPanel.style.display = "none";
    authButtons.style.display = "flex";
    adminPanel.style.display = "none";
}

function openAuth(mode) {
    authModal.style.display = "flex";
    loginForm.style.display = mode === "login" ? "block" : "none";
    registerForm.style.display = mode === "register" ? "block" : "none";
}

loginButton.addEventListener("click", () => openAuth("login"));
registerButton.addEventListener("click", () => openAuth("register"));
closeAuth.addEventListener("click", () => {
    authModal.style.display = "none";
});

authModal.addEventListener("click", (event) => {
    if (event.target === authModal) {
        authModal.style.display = "none";
    }
});

registerForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const message = document.getElementById("registerMessage");
    message.textContent = "Выполняется регистрация...";

    try {
        const response = await fetch("/api/register", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({
                username: document.getElementById("registerUsername").value,
                email: document.getElementById("registerEmail").value,
                password: document.getElementById("registerPassword").value
            })
        });

        const result = await response.json();

        if (response.ok) {
            message.textContent = result.message || "Аккаунт создан. Проверьте почту и подтвердите адрес.";
            registerForm.reset();
        } else {
            const detail = result.detail;

            if (Array.isArray(detail)) {
                message.textContent = detail.map(error =>
                    typeof error === "string"
                        ? error
                        : error.msg || "Проверьте введённые данные."
                ).join(" ");
            } else {
                message.textContent = detail || "Ошибка регистрации.";
            }
        }
    } catch (error) {
        message.textContent = "Ошибка соединения с сервером.";
        console.error(error);
    }
});

loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const message = document.getElementById("loginMessage");
    message.textContent = "Выполняется вход...";

    try {
        const response = await fetch("/api/login", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({
                email: document.getElementById("loginUsername").value,
                password: document.getElementById("loginPassword").value
            })
        });

        const result = await response.json();

        if (response.ok) {
            showUser(result.username, result.role);
            authModal.style.display = "none";
            loginForm.reset();
            message.textContent = "";
            loadEvents();
        } else {
            message.textContent = result.detail || "Ошибка входа.";
        }
    } catch (error) {
        message.textContent = "Ошибка соединения с сервером.";
        console.error(error);
    }
});

async function checkUser() {
    try {
        const response = await fetch("/api/me");

        if (response.ok) {
            const user = await response.json();
            showUser(user.username, user.role);
        } else {
            hideUser();
        }
    } catch (error) {
        hideUser();
        console.error("Ошибка проверки пользователя:", error);
    }
}

logoutButton.addEventListener("click", async () => {
    try {
        const response = await fetch("/api/logout", {method: "POST"});

        if (response.ok) {
            hideUser();
            loadEvents();
        }
    } catch (error) {
        console.error("Ошибка выхода:", error);
    }
});

eventForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const eventData = {
        title: document.getElementById("eventTitle").value.trim(),
        description: document.getElementById("eventDescription").value.trim(),
        event_date: document.getElementById("eventDate").value,
        city: document.getElementById("eventCity").value.trim(),
        venue: document.getElementById("eventVenue").value.trim(),
        image_url: document.getElementById("eventImage").value.trim(),
        price: document.getElementById("eventPrice").value.trim(),
        category: document.getElementById("eventCategory").value
    };

    const message = document.getElementById("adminMessage");
    message.textContent = "Сохранение мероприятия...";

    try {
        const response = await fetch("/api/events", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify(eventData)
        });

        const result = await response.json();
        message.style.display = "block";
        message.textContent = "Пароль: должно быть не менее 8 символов.";

        if (response.ok) {
            message.textContent = "Мероприятие успешно добавлено!";
            eventForm.reset();
            document.getElementById("eventCity").value = "Астана";
            await loadEvents();
            await loadAdminEvents();
        } else {
            message.textContent = result.detail || "Ошибка добавления.";
        }
    } catch (error) {
        message.textContent = "Не удалось связаться с сервером.";
        console.error(error);
    }
});


async function loadAdminEvents() {
    const list = document.getElementById("adminEventsList");
    if (!list) return;

    try {
        const response = await fetch("/api/events");
        if (!response.ok) throw new Error("Ошибка загрузки");

        const events = await response.json();
        list.innerHTML = "";

        if (events.length === 0) {
            list.textContent = "Мероприятий пока нет.";
            return;
        }

        events.forEach(event => {
            const item = document.createElement("div");
            item.className = "admin-event-item";

            const title = document.createElement("strong");
            title.textContent = event.title;

            const buttons = document.createElement("div");

            const editButton = document.createElement("button");
            editButton.type = "button";
            editButton.textContent = "Редактировать";
            editButton.addEventListener("click", () => editEvent(event));

            const deleteButton = document.createElement("button");
            deleteButton.type = "button";
            deleteButton.textContent = "Удалить";
            deleteButton.addEventListener("click", () => deleteEvent(event.id));

            buttons.append(editButton, deleteButton);
            item.append(title, buttons);
            list.appendChild(item);
        });
    } catch (error) {
        list.textContent = "Ошибка загрузки мероприятий.";
        console.error(error);
    }
}

async function editEvent(event) {
    const title = prompt("Название мероприятия:", event.title);
    if (title === null) return;

    const description = prompt("Описание:", event.description || "");
    if (description === null) return;

    const date = prompt(
        "Дата и время (например, 2027-02-20T18:00):",
        event.event_date.slice(0, 16)
    );
    if (date === null) return;

    const city = prompt("Город:", event.city || "Астана");
    if (city === null) return;

    const venue = prompt("Место проведения:", event.venue || "");
    if (venue === null) return;

    const imageUrl = prompt("Ссылка на изображение (можно оставить пустой):", event.image_url || "");
    if (imageUrl === null) return;

    const price = prompt("Цена:", event.price || "");
    if (price === null) return;

    const category = prompt("Категория:", event.category || "Музыка");
    if (category === null) return;

    try {
        const response = await fetch(`/api/events/${event.id}`, {
            method: "PUT",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({
                title: title.trim(),
                description: description.trim(),
                event_date: date,
                city: city.trim(),
                venue: venue.trim(),
                image_url: imageUrl.trim(),
                price: price.trim(),
                category: category.trim()
            })
        });

        const result = await response.json();

        if (response.ok) {
            alert("Мероприятие успешно обновлено!");
            await loadEvents();
            await loadAdminEvents();
        } else {
            alert(result.detail || "Ошибка обновления.");
        }
    } catch (error) {
        alert("Не удалось связаться с сервером.");
        console.error(error);
    }
}

async function deleteEvent(eventId) {
    if (!confirm("Точно удалить это мероприятие?")) return;

    try {
        const response = await fetch(`/api/events/${eventId}`, {
            method: "DELETE"
        });
        const result = await response.json();

        if (response.ok) {
            alert("Мероприятие успешно удалено!");
            await loadEvents();
            await loadAdminEvents();
        } else {
            alert(result.detail || "Ошибка удаления.");
        }
    } catch (error) {
        alert("Не удалось связаться с сервером.");
        console.error(error);
    }
}

loadEvents();
checkUser();
