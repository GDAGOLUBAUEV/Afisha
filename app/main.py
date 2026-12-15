from fastapi import FastAPI, Request, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from datetime import datetime
import os
from starlette.middleware.sessions import SessionMiddleware
from app.database import get_db_connection
from app.security import hash_password, verify_password 

class EventCreate(BaseModel):
    title: str
    description: str
    event_date: datetime
    city: str
    venue: str
    price: str
    category: str

class UserRegister(BaseModel):
    username: str
    email: str
    password: str

class UserLogin(BaseModel):
    username: str
    password: str


app = FastAPI()

app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SESSION_SECRET"),
    session_cookie="afisha_session",
    same_site="lax",
    https_only=False
)

app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")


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
    category: str = "all"
):
    connection = get_db_connection()

    try:
        cursor = connection.cursor()

        sql = """
            SELECT
                e.id,
                e.title,
                e.description,
                e.event_date,
                e.city,
                e.venue,
                e.price,
                c.name AS category
            FROM events e
            LEFT JOIN categories c ON e.category_id = c.id
        """

        conditions = []
        params = []

        if search:
            conditions.append("""
                (
                    e.title ILIKE %s
                    OR e.description ILIKE %s
                    OR e.city ILIKE %s
                    OR e.venue ILIKE %s
                )
            """)
            value = f"%{search}%"
            params.extend([value, value, value, value])

        if category != "all":
            conditions.append("c.name = %s")
            params.append(category)

        if conditions:
            sql += " WHERE " + " AND ".join(conditions)

        if sort == "date-asc":
            sql += " ORDER BY e.event_date ASC"
        elif sort == "date-desc":
            sql += " ORDER BY e.event_date DESC"

        cursor.execute(sql, params)
        events = cursor.fetchall()

        result = [
            {
                "id": event[0],
                "title": event[1],
                "description": event[2],
                "event_date": event[3],
                "city": event[4],
                "venue": event[5],
                "price": event[6],
                "category": event[7]
            }
            for event in events
        ]

        return result

    finally:
        cursor.close()
        connection.close()


@app.post("/api/events")
def create_event(request: Request, event_data: EventCreate):
    check_admin(request)
    connection = get_db_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            "SELECT id FROM categories WHERE name = %s",
            (event_data.category,)
        )

        category = cursor.fetchone()

        if category is None:
            cursor.execute(
                "INSERT INTO categories (name) VALUES (%s) RETURNING id",
                (event_data.category,)
            )
            category = cursor.fetchone()

        category_id = category[0]

        cursor.execute("""
            INSERT INTO events
            (title, description, event_date, city, venue, price, category_id)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING id, title
        """, (
            event_data.title,
            event_data.description,
            event_data.event_date,
            event_data.city,
            event_data.venue,
            event_data.price,
            category_id
        ))

        new_event = cursor.fetchone()
        connection.commit()

        return {
            "message": "Мероприятие успешно добавлено!",
            "id": new_event[0],
            "title": new_event[1]
        }

    except Exception as error:
        connection.rollback()
        raise HTTPException(status_code=500, detail=str(error))

    finally:
        cursor.close()
        connection.close()

    
@app.delete("/api/events/{event_id}")
def delete_event(event_id: int, request: Request):
    check_admin(request)
    connection = get_db_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            "DELETE FROM events WHERE id = %s RETURNING id",
            (event_id,)
        )

        deleted_event = cursor.fetchone()

        if deleted_event is None:
            raise HTTPException(
                status_code=404,
                detail="Мероприятие не найдено"
            )

        connection.commit()

        return {
            "message": "Мероприятие успешно удалено!",
            "id": deleted_event[0]
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()


@app.put("/api/events/{event_id}")
def update_event(event_id: int, request: Request, event_data: EventCreate):
    check_admin(request)
    connection = get_db_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            "SELECT id FROM categories WHERE name = %s",
            (event_data.category,)
        )

        category = cursor.fetchone()

        if category is None:
            cursor.execute(
                "INSERT INTO categories (name) VALUES (%s) RETURNING id",
                (event_data.category,)
            )
            category = cursor.fetchone()

        category_id = category[0]

        cursor.execute("""
            UPDATE events
            SET title = %s,
                description = %s,
                event_date = %s,
                city = %s,
                venue = %s,
                price = %s,
                category_id = %s
            WHERE id = %s
            RETURNING id, title
        """, (
            event_data.title,
            event_data.description,
            event_data.event_date,
            event_data.city,
            event_data.venue,
            event_data.price,
            category_id,
            event_id
        ))

        updated_event = cursor.fetchone()

        if updated_event is None:
            raise HTTPException(
                status_code=404,
                detail="Мероприятие не найдено"
            )

        connection.commit()

        return {
            "message": "Мероприятие успешно обновлено!",
            "id": updated_event[0],
            "title": updated_event[1]
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()

@app.post("/api/register")
def register_user(user: UserRegister):
    connection = get_db_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            "SELECT id FROM users WHERE username = %s OR email = %s",
            (user.username, user.email)
        )

        existing_user = cursor.fetchone()

        if existing_user:
            raise HTTPException(
                status_code=400,
                detail="Пользователь уже существует"
            )

        password_hash = hash_password(user.password)

        cursor.execute("""
            INSERT INTO users (username, email, password_hash)
            VALUES (%s, %s, %s)
            RETURNING id, username, email, role
        """, (
            user.username,
            user.email,
            password_hash
        ))

        new_user = cursor.fetchone()
        connection.commit()

        return {
            "message": "Регистрация успешна!",
            "id": new_user[0],
            "username": new_user[1],
            "email": new_user[2],
            "role": new_user[3]
        }

    except HTTPException:
        connection.rollback()
        raise

    except Exception:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail="Ошибка при регистрации"
        )

    finally:
        cursor.close()
        connection.close()

@app.post("/api/login")
def login_user(request: Request, user: UserLogin):
    connection = get_db_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT id, username, email, password_hash, role
            FROM users
            WHERE username = %s
            """,
            (user.username,)
        )

        existing_user = cursor.fetchone()

        if existing_user is None:
            raise HTTPException(
                status_code=401,
                detail="Неверный логин или пароль"
            )

        if not verify_password(user.password, existing_user[3]):
            raise HTTPException(
                status_code=401,
                detail="Неверный логин или пароль"
            )

        request.session["user_id"] = existing_user[0]
        request.session["username"] = existing_user[1]
        request.session["role"] = existing_user[4]

        return {
            "message": "Вход выполнен успешно!",
            "id": existing_user[0],
            "username": existing_user[1],
            "email": existing_user[2],
            "role": existing_user[4]
        }

    finally:
        cursor.close()
        connection.close()

@app.get("/api/me")
def get_current_user(request: Request):
    if "user_id" not in request.session:
        raise HTTPException(
            status_code=401,
            detail="Пользователь не авторизован"
        )

    return {
        "id": request.session["user_id"],
        "username": request.session["username"],
        "role": request.session["role"]
    }   

def check_admin(request: Request):
    if "user_id" not in request.session:
        raise HTTPException(
            status_code=401,
            detail="Необходимо войти в аккаунт"
        )

    if request.session.get("role") != "admin":
        raise HTTPException(
            status_code=403,
            detail="Недостаточно прав. Требуется администратор"
        )

@app.post("/api/logout")
def logout_user(request: Request):
    request.session.clear()

    return {
        "message": "Вы успешно вышли из аккаунта"
    }  