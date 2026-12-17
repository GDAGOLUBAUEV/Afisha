import os
import secrets
import smtplib
from email.message import EmailMessage
from datetime import timedelta
from datetime import datetime
from urllib.parse import urlparse

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
from starlette.middleware.sessions import SessionMiddleware

from app.database import get_db_connection
from app.security import hash_password, verify_password


load_dotenv()

SESSION_SECRET = os.getenv("SESSION_SECRET")
if not SESSION_SECRET:
    raise RuntimeError(
        "Не задан SESSION_SECRET. Добавьте его в файл .env."
    )


class EventCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(min_length=1)
    event_date: datetime
    city: str = Field(min_length=1, max_length=100)
    venue: str = Field(min_length=1, max_length=200)
    price: str = Field(min_length=1, max_length=100)
    category: str = Field(min_length=1, max_length=100)
    image_url: str = ""


class UserRegister(BaseModel):
    username: str = Field(min_length=3, max_length=100)
    email: str = Field(min_length=5, max_length=200)
    password: str = Field(min_length=8, max_length=128)

class UserLogin(BaseModel):
    email: str = Field(min_length=5, max_length=200)
    password: str = Field(min_length=1, max_length=128)


app = FastAPI(title="Афиша — мероприятия Астаны")

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = []

    field_names = {
        "username": "Логин",
        "email": "Электронная почта",
        "password": "Пароль",
        "title": "Название",
        "description": "Описание",
        "event_date": "Дата мероприятия",
        "city": "Город",
        "venue": "Место проведения",
        "price": "Цена",
        "category": "Категория",
    }

    for error in exc.errors():
        field = field_names.get(error["loc"][-1], "Поле")

        if error["type"] == "string_too_short":
            message = f"{field}: должно быть не менее {error['ctx']['min_length']} символов."
        elif error["type"] == "string_too_long":
            message = f"{field}: должно быть не более {error['ctx']['max_length']} символов."
        elif error["type"] == "missing":
            message = f"{field}: обязательно для заполнения."
        else:
            message = f"{field}: проверьте введённые данные."

        errors.append(message)

    return JSONResponse(
        status_code=422,
        content={"detail": errors}
    )

app.add_middleware(
    SessionMiddleware,
    secret_key=SESSION_SECRET,
    session_cookie="afisha_session",
    same_site="lax",
    https_only=False,
)

app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")


def validate_image_url(image_url: str) -> str:
    """Разрешает пустую ссылку или обычный HTTP(S)-адрес изображения."""
    image_url = image_url.strip()
    if not image_url:
        return ""

    parsed_url = urlparse(image_url)
    if parsed_url.scheme not in ("http", "https") or not parsed_url.netloc:
        raise HTTPException(
            status_code=400,
            detail="Ссылка на изображение должна начинаться с http:// или https://",
        )
    return image_url


def check_admin(request: Request) -> None:
    if "user_id" not in request.session:
        raise HTTPException(
            status_code=401,
            detail="Необходимо войти в аккаунт",
        )

    if request.session.get("role") != "admin":
        raise HTTPException(
            status_code=403,
            detail="Недостаточно прав. Требуется администратор",
        )


def get_or_create_category(cursor, category_name: str) -> int:
    cursor.execute(
        "SELECT id FROM categories WHERE name = %s",
        (category_name.strip(),),
    )
    category = cursor.fetchone()

    if category is None:
        cursor.execute(
            """
            INSERT INTO categories (name)
            VALUES (%s)
            RETURNING id
            """,
            (category_name.strip(),),
        )
        category = cursor.fetchone()

    return category[0]


def event_to_dict(event) -> dict:
    return {
        "id": event[0],
        "title": event[1],
        "description": event[2],
        "event_date": event[3],
        "city": event[4],
        "venue": event[5],
        "price": event[6],
        "category": event[7],
        "image_url": event[8] or "",
        "status": event[9] if len(event) > 9 else "approved",
        "user_id": event[10] if len(event) > 10 else None,
    }


EVENT_SELECT = """
    SELECT
        e.id,
        e.title,
        e.description,
        e.event_date,
        e.city,
        e.venue,
        e.price,
        c.name AS category,
        e.image_url,
        e.status,
        e.user_id
    FROM events e
    LEFT JOIN categories c ON e.category_id = c.id
"""


@app.get("/")
def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
    )


@app.get("/events/{event_id}")
def event_detail(request: Request, event_id: int):
    return templates.TemplateResponse(
        request=request,
        name="event_detail.html",
        context={"event_id": event_id},
    )


@app.get("/api/events")
def get_events(
    search: str = "",
    sort: str = "default",
    category: str = "all",
):
    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        sql = EVENT_SELECT
        conditions = ["e.status = 'approved'"]
        params = []

        if search.strip():
            conditions.append(
                """
                (
                    e.title ILIKE %s
                    OR e.description ILIKE %s
                    OR e.city ILIKE %s
                    OR e.venue ILIKE %s
                )
                """
            )
            search_value = f"%{search.strip()}%"
            params.extend([search_value] * 4)

        if category != "all":
            conditions.append("c.name = %s")
            params.append(category)

        if conditions:
            sql += " WHERE " + " AND ".join(conditions)

        if sort == "date-asc":
            sql += " ORDER BY e.event_date ASC"
        elif sort == "date-desc":
            sql += " ORDER BY e.event_date DESC"
        else:
            sql += " ORDER BY e.event_date ASC"

        cursor.execute(sql, params)
        return [event_to_dict(event) for event in cursor.fetchall()]

    finally:
        cursor.close()
        connection.close()


@app.get("/api/events/{event_id}")
def get_event(event_id: int):
    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            EVENT_SELECT + " WHERE e.id = %s AND e.status = 'approved'",
            (event_id,),
        )
        event = cursor.fetchone()

        if event is None:
            raise HTTPException(
                status_code=404,
                detail="Мероприятие не найдено",
            )

        return event_to_dict(event)

    finally:
        cursor.close()
        connection.close()


@app.post("/api/events")
def create_event(request: Request, event_data: EventCreate):
    check_admin(request)
    image_url = validate_image_url(event_data.image_url)
    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        category_id = get_or_create_category(cursor, event_data.category)

        cursor.execute(
            """
            INSERT INTO events
                (title, description, event_date, city, venue, price,
                 image_url, category_id)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id, title
            """,
            (
                event_data.title.strip(),
                event_data.description.strip(),
                event_data.event_date,
                event_data.city.strip(),
                event_data.venue.strip(),
                event_data.price.strip(),
                image_url,
                category_id,
            ),
        )
        new_event = cursor.fetchone()
        connection.commit()

        return {
            "message": "Мероприятие успешно добавлено!",
            "id": new_event[0],
            "title": new_event[1],
        }

    except HTTPException:
        connection.rollback()
        raise
    except Exception:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail="Не удалось добавить мероприятие",
        )
    finally:
        cursor.close()
        connection.close()


@app.put("/api/events/{event_id}")
def update_event(
    event_id: int,
    request: Request,
    event_data: EventCreate,
):
    check_admin(request)
    image_url = validate_image_url(event_data.image_url)
    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        category_id = get_or_create_category(cursor, event_data.category)

        cursor.execute(
            """
            UPDATE events
            SET title = %s,
                description = %s,
                event_date = %s,
                city = %s,
                venue = %s,
                price = %s,
                image_url = %s,
                category_id = %s
            WHERE id = %s
            RETURNING id, title
            """,
            (
                event_data.title.strip(),
                event_data.description.strip(),
                event_data.event_date,
                event_data.city.strip(),
                event_data.venue.strip(),
                event_data.price.strip(),
                image_url,
                category_id,
                event_id,
            ),
        )
        updated_event = cursor.fetchone()

        if updated_event is None:
            raise HTTPException(
                status_code=404,
                detail="Мероприятие не найдено",
            )

        connection.commit()
        return {
            "message": "Мероприятие успешно обновлено!",
            "id": updated_event[0],
            "title": updated_event[1],
        }

    except HTTPException:
        connection.rollback()
        raise
    except Exception:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail="Не удалось обновить мероприятие",
        )
    finally:
        cursor.close()
        connection.close()


@app.delete("/api/events/{event_id}")
def delete_event(event_id: int, request: Request):
    check_admin(request)
    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            "DELETE FROM events WHERE id = %s RETURNING id",
            (event_id,),
        )
        deleted_event = cursor.fetchone()

        if deleted_event is None:
            raise HTTPException(
                status_code=404,
                detail="Мероприятие не найдено",
            )

        connection.commit()
        return {
            "message": "Мероприятие успешно удалено!",
            "id": deleted_event[0],
        }

    except HTTPException:
        connection.rollback()
        raise
    except Exception:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail="Не удалось удалить мероприятие",
        )
    finally:
        cursor.close()
        connection.close()



@app.post("/api/login")
def login_user(request: Request, user: UserLogin):
    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            SELECT id, username, email, password_hash, role, email_verified
            FROM users
            WHERE email = %s
            """,
            (user.email.strip().lower(),),
        )
        existing_user = cursor.fetchone()

        if existing_user is None or not verify_password(
            user.password,
            existing_user[3],
        ):
            raise HTTPException(
                status_code=401,
                detail="Неверная почта или пароль",
            )

        request.session.clear()
        request.session["user_id"] = existing_user[0]
        request.session["username"] = existing_user[1]
        request.session["role"] = existing_user[4]
        request.session["email_verified"] = existing_user[5]

        return {
            "message": "Вход выполнен успешно!",
            "id": existing_user[0],
            "username": existing_user[1],
            "email": existing_user[2],
            "role": existing_user[4],
            "email_verified": existing_user[5],
        }

    finally:
        cursor.close()
        connection.close()



@app.get("/api/me")
def get_current_user(request: Request):
    if "user_id" not in request.session:
        raise HTTPException(
            status_code=401,
            detail="Пользователь не авторизован",
        )

    return {
        "id": request.session["user_id"],
        "username": request.session["username"],
        "role": request.session["role"],
        "email_verified": request.session.get("email_verified", False),
    }


@app.post("/api/logout")
def logout_user(request: Request):
    request.session.clear()
    return {"message": "Вы успешно вышли из аккаунта"}



def require_login(request: Request):
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Войдите в аккаунт")
    return user_id


def require_roles(request: Request, *roles):
    require_login(request)
    if request.session.get("role") not in roles:
        raise HTTPException(status_code=403, detail="Недостаточно прав")


def send_verification_email(email: str, token: str):
    host = os.getenv("SMTP_HOST")
    port = int(os.getenv("SMTP_PORT", "587"))
    sender = os.getenv("SMTP_EMAIL")
    password = os.getenv("SMTP_PASSWORD")
    if not all([host, sender, password]):
        raise HTTPException(
            status_code=503,
            detail="Подтверждение почты ещё не настроено. Администратору нужно заполнить SMTP-настройки в .env.",
        )
    message = EmailMessage()
    message["Subject"] = "Подтверждение электронной почты — Афиша"
    message["From"] = sender
    message["To"] = email
    link = f"{os.getenv('APP_BASE_URL', 'http://127.0.0.1:8001')}/verify-email?token={token}"
    message.set_content(f"Здравствуйте! Подтвердите почту, перейдя по ссылке:\n{link}\n\nЕсли вы не регистрировались на сайте, проигнорируйте это письмо.")
    with smtplib.SMTP(host, port, timeout=15) as smtp:
        smtp.starttls()
        smtp.login(sender, password)
        smtp.send_message(message)


def create_notification(cursor, user_id: int, message: str):
    cursor.execute(
        "INSERT INTO notifications (user_id, message) VALUES (%s, %s)",
        (user_id, message),
    )


@app.get("/workspace")
def workspace_page(request: Request):
    if "user_id" not in request.session:
        return templates.TemplateResponse(request=request, name="index.html")
    return templates.TemplateResponse(request=request, name="workspace.html")


@app.get("/moderation")
def moderation_page(request: Request):
    require_roles(request, "moderator", "admin")
    return templates.TemplateResponse(request=request, name="moderation.html")


@app.get("/verify-email")
def verify_email_page(request: Request):
    return templates.TemplateResponse(request=request, name="verify_email.html")


@app.post("/api/register")
def register_user(user: UserRegister):
    connection = get_db_connection()
    cursor = connection.cursor()
    try:
        cursor.execute(
    "SELECT id FROM users WHERE email = %s",
    (user.email.strip().lower(),)
)
if cursor.fetchone():
    raise HTTPException(
        status_code=400,
        detail="Пользователь с такой электронной почтой уже существует"
    )
        token = secrets.token_urlsafe(32)
        cursor.execute(
            """INSERT INTO users (username, email, password_hash, role, email_verified, verification_token, verification_expires)
               VALUES (%s, %s, %s, 'user', FALSE, %s, NOW() + INTERVAL '24 hours') RETURNING id""",
            (user.username.strip(), user.email.strip().lower(), hash_password(user.password), token),
        )
        user_id = cursor.fetchone()[0]
        connection.commit()
        send_verification_email(user.email.strip().lower(), token)
        return {"message": "Аккаунт создан. Проверьте почту и подтвердите адрес перед отправкой мероприятий.", "id": user_id}
    except HTTPException:
        connection.rollback()
        raise
    except Exception as exc:
        connection.rollback()
        if isinstance(exc, smtplib.SMTPException) or isinstance(exc, OSError):
            raise HTTPException(status_code=502, detail="Не удалось отправить письмо. Проверьте SMTP-настройки.")
        raise
    finally:
        cursor.close()
        connection.close()


@app.post("/api/verify-email")
def verify_email(token: str):
    connection = get_db_connection()
    cursor = connection.cursor()
    try:
        cursor.execute(
            """UPDATE users SET email_verified = TRUE, verification_token = NULL, verification_expires = NULL
               WHERE verification_token = %s AND verification_expires > NOW() RETURNING id""",
            (token,),
        )
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=400, detail="Ссылка недействительна или срок её действия истёк")
        connection.commit()
        return {"message": "Почта подтверждена. Теперь можно отправлять мероприятия."}
    except HTTPException:
        connection.rollback()
        raise
    finally:
        cursor.close()
        connection.close()


@app.get("/api/workspace")
def get_workspace(request: Request):
    user_id = require_login(request)
    connection = get_db_connection()
    cursor = connection.cursor()
    try:
        cursor.execute("SELECT email, email_verified, role FROM users WHERE id = %s", (user_id,))
        account = cursor.fetchone()
        cursor.execute(
            """SELECT e.id, e.title, e.status, e.moderation_comment, e.event_date, c.name
               FROM events e LEFT JOIN categories c ON c.id = e.category_id
               WHERE e.user_id = %s ORDER BY e.created_at DESC""", (user_id,)
        )
        events = [{"id": r[0], "title": r[1], "status": r[2], "comment": r[3], "event_date": r[4], "category": r[5]} for r in cursor.fetchall()]
        cursor.execute("SELECT id, message, is_read, created_at FROM notifications WHERE user_id = %s ORDER BY created_at DESC LIMIT 30", (user_id,))
        notifications = [{"id": r[0], "message": r[1], "is_read": r[2], "created_at": r[3]} for r in cursor.fetchall()]
        return {"email": account[0], "email_verified": account[1], "role": account[2], "events": events, "notifications": notifications}
    finally:
        cursor.close()
        connection.close()


@app.post("/api/submissions")
def submit_event(request: Request, event_data: EventCreate):
    user_id = require_login(request)
    connection = get_db_connection()
    cursor = connection.cursor()
    try:
        cursor.execute("SELECT email_verified, role FROM users WHERE id = %s", (user_id,))
        account = cursor.fetchone()
        if not account or not account[0]:
            raise HTTPException(status_code=403, detail="Сначала подтвердите электронную почту")
        if account[1] not in ("user", "organizer"):
            raise HTTPException(status_code=403, detail="Эта роль не может отправлять мероприятия")
        category_id = get_or_create_category(cursor, event_data.category)
        image_url = validate_image_url(event_data.image_url)
        cursor.execute(
            """INSERT INTO events (title, description, event_date, city, venue, price, image_url, category_id, user_id, status)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,'pending') RETURNING id""",
            (event_data.title.strip(), event_data.description.strip(), event_data.event_date, event_data.city.strip(), event_data.venue.strip(), event_data.price.strip(), image_url, category_id, user_id),
        )
        event_id = cursor.fetchone()[0]
        cursor.execute("UPDATE users SET role = 'organizer' WHERE id = %s AND role = 'user'", (user_id,))
        cursor.execute("SELECT id FROM users WHERE role IN ('moderator','admin')")
        for row in cursor.fetchall():
            create_notification(cursor, row[0], f"Новое мероприятие #{event_id} ожидает модерации.")
        connection.commit()
        return {"message": "Мероприятие отправлено на модерацию", "id": event_id, "status": "pending"}
    except HTTPException:
        connection.rollback()
        raise
    except Exception:
        connection.rollback()
        raise HTTPException(status_code=500, detail="Не удалось отправить мероприятие")
    finally:
        cursor.close()
        connection.close()


@app.put("/api/submissions/{event_id}")
def edit_own_event(event_id: int, request: Request, event_data: EventCreate):
    user_id = require_login(request)
    connection = get_db_connection()
    cursor = connection.cursor()
    try:
        cursor.execute("SELECT id FROM events WHERE id = %s AND user_id = %s", (event_id, user_id))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Ваше мероприятие не найдено")
        category_id = get_or_create_category(cursor, event_data.category)
        cursor.execute(
            """INSERT INTO event_revisions (event_id, title, description, event_date, city, venue, price, image_url, category_id, status)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,'pending')""",
            (event_id, event_data.title.strip(), event_data.description.strip(), event_data.event_date, event_data.city.strip(), event_data.venue.strip(), event_data.price.strip(), validate_image_url(event_data.image_url), category_id),
        )
        cursor.execute("UPDATE events SET has_pending_revision = TRUE WHERE id = %s", (event_id,))
        cursor.execute("SELECT id FROM users WHERE role IN ('moderator','admin')")
        for row in cursor.fetchall():
            create_notification(cursor, row[0], f"Изменения мероприятия #{event_id} ожидают модерации.")
        connection.commit()
        return {"message": "Изменения отправлены на повторную модерацию"}
    except HTTPException:
        connection.rollback()
        raise
    except Exception:
        connection.rollback()
        raise HTTPException(status_code=500, detail="Не удалось отправить изменения")
    finally:
        cursor.close()
        connection.close()


@app.get("/api/moderation")
def moderation_queue(request: Request):
    require_roles(request, "moderator", "admin")
    connection = get_db_connection()
    cursor = connection.cursor()
    try:
        cursor.execute(
            """SELECT e.id,e.title,e.description,e.event_date,e.city,e.venue,e.price,e.image_url,c.name,u.username
               FROM events e LEFT JOIN categories c ON c.id=e.category_id LEFT JOIN users u ON u.id=e.user_id
               WHERE e.status='pending' ORDER BY e.created_at ASC"""
        )
        submissions = [{"id":r[0],"title":r[1],"description":r[2],"event_date":r[3],"city":r[4],"venue":r[5],"price":r[6],"image_url":r[7],"category":r[8],"author":r[9]} for r in cursor.fetchall()]
        cursor.execute(
            """SELECT r.id,r.event_id,r.title,r.description,r.event_date,r.city,r.venue,r.price,r.image_url,c.name,u.username
               FROM event_revisions r JOIN events e ON e.id=r.event_id LEFT JOIN categories c ON c.id=r.category_id LEFT JOIN users u ON u.id=e.user_id
               WHERE r.status='pending' ORDER BY r.created_at ASC"""
        )
        revisions = [{"revision_id":r[0],"id":r[1],"title":r[2],"description":r[3],"event_date":r[4],"city":r[5],"venue":r[6],"price":r[7],"image_url":r[8],"category":r[9],"author":r[10]} for r in cursor.fetchall()]
        return {"submissions": submissions, "revisions": revisions}
    finally:
        cursor.close()
        connection.close()


@app.post("/api/moderation/{event_id}/{decision}")
def moderate_event(event_id: int, decision: str, request: Request, comment: str = ""):
    require_roles(request, "moderator", "admin")
    if decision not in ("approve", "reject"):
        raise HTTPException(status_code=400, detail="Неизвестное решение")
    connection = get_db_connection()
    cursor = connection.cursor()
    try:
        cursor.execute("SELECT user_id,title FROM events WHERE id=%s AND status='pending'", (event_id,))
        event = cursor.fetchone()
        if not event:
            raise HTTPException(status_code=404, detail="Заявка не найдена")
        status = "approved" if decision == "approve" else "rejected"
        cursor.execute("UPDATE events SET status=%s, moderation_comment=%s, moderated_by=%s, moderated_at=NOW() WHERE id=%s", (status, comment.strip(), request.session["user_id"], event_id))
        cursor.execute("INSERT INTO moderation_log (event_id, moderator_id, decision, comment) VALUES (%s,%s,%s,%s)", (event_id, request.session["user_id"], status, comment.strip()))
        if event[0]: create_notification(cursor, event[0], f"Мероприятие «{event[1]}»: {'одобрено и опубликовано' if status == 'approved' else 'отклонено'}. {comment.strip()}")
        connection.commit()
        return {"message": "Решение сохранено", "status": status}
    except HTTPException:
        connection.rollback(); raise
    except Exception:
        connection.rollback(); raise HTTPException(status_code=500, detail="Ошибка модерации")
    finally:
        cursor.close(); connection.close()


@app.post("/api/moderation/revisions/{revision_id}/{decision}")
def moderate_revision(revision_id: int, decision: str, request: Request, comment: str = ""):
    require_roles(request, "moderator", "admin")
    if decision not in ("approve", "reject"):
        raise HTTPException(status_code=400, detail="Неизвестное решение")
    connection = get_db_connection(); cursor = connection.cursor()
    try:
        cursor.execute("SELECT event_id,title,description,event_date,city,venue,price,image_url,category_id FROM event_revisions WHERE id=%s AND status='pending'", (revision_id,))
        rev = cursor.fetchone()
        if not rev: raise HTTPException(status_code=404, detail="Изменения не найдены")
        cursor.execute("SELECT user_id FROM events WHERE id=%s", (rev[0],)); owner=cursor.fetchone()[0]
        status = "approved" if decision == "approve" else "rejected"
        if decision == "approve":
            cursor.execute("UPDATE events SET title=%s,description=%s,event_date=%s,city=%s,venue=%s,price=%s,image_url=%s,category_id=%s,has_pending_revision=FALSE,status='approved',moderation_comment=NULL WHERE id=%s", (*rev[1:], rev[0]))
        else:
            cursor.execute("UPDATE events SET has_pending_revision=FALSE,moderation_comment=%s WHERE id=%s", (comment.strip(), rev[0]))
        cursor.execute("UPDATE event_revisions SET status=%s,moderation_comment=%s,moderated_by=%s,moderated_at=NOW() WHERE id=%s", (status,comment.strip(),request.session['user_id'],revision_id))
        cursor.execute("INSERT INTO moderation_log (event_id,moderator_id,decision,comment) VALUES (%s,%s,%s,%s)", (rev[0],request.session['user_id'],status,comment.strip()))
        if owner: create_notification(cursor, owner, "Изменения мероприятия одобрены." if decision=="approve" else f"Изменения отклонены. {comment.strip()}")
        connection.commit(); return {"message":"Решение сохранено"}
    except HTTPException:
        connection.rollback(); raise
    except Exception:
        connection.rollback(); raise HTTPException(status_code=500,detail="Ошибка обработки изменений")
    finally:
        cursor.close(); connection.close()


@app.get("/api/admin/users")
def admin_users(request: Request):
    require_roles(request, "admin")
    connection=get_db_connection(); cursor=connection.cursor()
    try:
        cursor.execute("SELECT id,username,email,role,email_verified FROM users ORDER BY id")
        return [{"id":r[0],"username":r[1],"email":r[2],"role":r[3],"email_verified":r[4]} for r in cursor.fetchall()]
    finally: cursor.close(); connection.close()


@app.patch("/api/admin/users/{user_id}/role")
def change_user_role(user_id: int, role: str, request: Request):
    require_roles(request, "admin")
    if role not in ("user","organizer","moderator","admin"):
        raise HTTPException(status_code=400,detail="Недопустимая роль")
    if user_id == request.session["user_id"] and role != "admin":
        raise HTTPException(status_code=400,detail="Нельзя снять собственную роль администратора этим действием")
    connection=get_db_connection(); cursor=connection.cursor()
    try:
        cursor.execute("UPDATE users SET role=%s WHERE id=%s RETURNING id",(role,user_id))
        if not cursor.fetchone(): raise HTTPException(status_code=404,detail="Пользователь не найден")
        connection.commit(); return {"message":"Роль обновлена"}
    except HTTPException: connection.rollback(); raise
    finally: cursor.close(); connection.close()


@app.post("/api/notifications/{notification_id}/read")
def mark_notification_read(notification_id: int, request: Request):
    user_id=require_login(request); connection=get_db_connection(); cursor=connection.cursor()
    try:
        cursor.execute("UPDATE notifications SET is_read=TRUE WHERE id=%s AND user_id=%s",(notification_id,user_id)); connection.commit(); return {"message":"Уведомление прочитано"}
    finally: cursor.close(); connection.close()


@app.delete("/api/my-events/{event_id}")
def delete_own_event(event_id: int, request: Request):
    user_id = require_login(request)
    connection = get_db_connection(); cursor = connection.cursor()
    try:
        cursor.execute("DELETE FROM events WHERE id=%s AND user_id=%s RETURNING id", (event_id, user_id))
        row = cursor.fetchone()
        if not row: raise HTTPException(status_code=404, detail="Ваше мероприятие не найдено")
        connection.commit(); return {"message":"Ваше мероприятие удалено"}
    except HTTPException:
        connection.rollback(); raise
    finally:
        cursor.close(); connection.close()


@app.get("/api/my-events/{event_id}")
def get_own_event(event_id: int, request: Request):
    user_id = require_login(request)
    connection = get_db_connection(); cursor = connection.cursor()
    try:
        cursor.execute(
            """SELECT e.title,e.description,e.event_date,e.city,e.venue,e.price,e.image_url,c.name
               FROM events e LEFT JOIN categories c ON c.id=e.category_id WHERE e.id=%s AND e.user_id=%s""",
            (event_id,user_id),
        )
        r=cursor.fetchone()
        if not r: raise HTTPException(status_code=404,detail="Мероприятие не найдено")
        return {"title":r[0],"description":r[1],"event_date":r[2],"city":r[3],"venue":r[4],"price":r[5],"image_url":r[6] or "","category":r[7] or ""}
    finally:
        cursor.close(); connection.close()

@app.get("/api/moderation/history")
def moderation_history(request: Request):
    require_roles(request, "moderator", "admin")
    connection = get_db_connection(); cursor = connection.cursor()
    try:
        cursor.execute("""SELECT l.id,l.event_id,l.decision,l.comment,l.created_at,u.username
                          FROM moderation_log l LEFT JOIN users u ON u.id=l.moderator_id
                          ORDER BY l.created_at DESC LIMIT 100""")
        return [{"id":r[0],"event_id":r[1],"decision":r[2],"comment":r[3],"created_at":r[4],"moderator":r[5]} for r in cursor.fetchall()]
    finally:
        cursor.close(); connection.close()
