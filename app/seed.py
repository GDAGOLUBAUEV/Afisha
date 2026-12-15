from app.database import SessionLocal
from app.models import Event, Category
from datetime import datetime

db = SessionLocal()

events = [
    {
        "title": "Фестиваль современной музыки",
        "description": "Тестовое мероприятие для проверки сайта Афиша.",
        "event_date": datetime(2027, 1, 15, 18, 0),
        "city": "Астана",
        "venue": "Дворец мира и согласия",
        "price": "Бесплатно",
        "category": "Музыка"
    },
    {
        "title": "Выставка цифрового искусства",
        "description": "Тестовая выставка для проверки каталога мероприятий.",
        "event_date": datetime(2027, 1, 20, 12, 0),
        "city": "Астана",
        "venue": "EXPO",
        "price": "2000 ₸",
        "category": "Искусство"
    },
    {
        "title": "Вечер настольных игр",
        "description": "Тестовая встреча для любителей настольных игр.",
        "event_date": datetime(2027, 1, 25, 16, 0),
        "city": "Астана",
        "venue": "Тестовая площадка",
        "price": "1500 ₸",
        "category": "Образование"
    }
]

try:
    for item in events:
        category = db.query(Category).filter_by(
            name=item["category"]
        ).first()

        if category is None:
            category = Category(name=item["category"])
            db.add(category)
            db.flush()

        event = db.query(Event).filter_by(
            title=item["title"]
        ).first()

        if event is None:
            event = Event(
                title=item["title"],
                description=item["description"],
                event_date=item["event_date"],
                city=item["city"],
                venue=item["venue"],
                price=item["price"]
            )
            db.add(event)

        event.category = category

    db.commit()
    print("Мероприятия и категории успешно обновлены!")

except Exception:
    db.rollback()
    raise

finally:
    db.close()