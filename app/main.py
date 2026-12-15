from fastapi import FastAPI, Request, Depends
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from sqlalchemy import or_
from app.database import SessionLocal
from app.models import Event, Category
from datetime import datetime
from pydantic import BaseModel
from fastapi import HTTPException

class EventCreate(BaseModel):
    title: str
    description: str
    event_date: datetime
    city: str
    venue: str
    price: str
    category: str

app = FastAPI()

app.mount("/static", StaticFiles(directory="app/static"), name="static")

templates = Jinja2Templates(directory="app/templates")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.get("/")
def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html"
    )


@app.get("/api/events")
def get_events(
    search: str = "",
    sort: str = "default",
    category: str = "all",
    db: Session = Depends(get_db)
):
    query = db.query(Event).join(
        Category,
        Event.category_id == Category.id,
        isouter=True
    )

    if search:
        query = query.filter(
            or_(
                Event.title.ilike(f"%{search}%"),
                Event.description.ilike(f"%{search}%"),
                Event.city.ilike(f"%{search}%"),
                Event.venue.ilike(f"%{search}%")
            )
        )

    if category != "all":
        query = query.filter(Category.name == category)

    if sort == "date-asc":
        query = query.order_by(Event.event_date.asc())
    elif sort == "date-desc":
        query = query.order_by(Event.event_date.desc())

    events = query.all()

    return [
        {
            "id": event.id,
            "title": event.title,
            "description": event.description,
            "event_date": event.event_date,
            "city": event.city,
            "venue": event.venue,
            "price": event.price,
            "category": event.category.name if event.category else None
        }
        for event in events
    ]
    
@app.post("/api/events")
def create_event(
    event_data: EventCreate,
    db: Session = Depends(get_db)
):
    category = db.query(Category).filter(
        Category.name == event_data.category
    ).first()

    if category is None:
        category = Category(name=event_data.category)
        db.add(category)
        db.flush()

    new_event = Event(
        title=event_data.title,
        description=event_data.description,
        event_date=event_data.event_date,
        city=event_data.city,
        venue=event_data.venue,
        price=event_data.price,
        category=category
    )

    db.add(new_event)
    db.commit()
    db.refresh(new_event)

    return {
        "message": "Мероприятие успешно добавлено!",
        "id": new_event.id,
        "title": new_event.title
    }