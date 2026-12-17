import ipaddress
import secrets
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from math import ceil

import oracledb
from flask import Flask, abort, flash, redirect, render_template, request, session, url_for

from database import DEFAULTS, FOREIGN_KEYS, LABELS, STATUSES, TABLES, choices_for, create_pool, fields_for, query
from reports import REPORTS

app = Flask(__name__)
app.config.update(SECRET_KEY=secrets.token_bytes(32), MAX_CONTENT_LENGTH=64 * 1024)
pool = create_pool()
PAGE_SIZE = 25
DEMO_NETWORK = ipaddress.ip_network("192.0.2.0/24")
DEMO_ADDRESS = "192.0.2.61"
DEMO_PASSWORD = "Demo61!"

ACTIVE_DEMO_BLOCK = """
    SELECT id_blokirovki FROM blokirovka_ip
    WHERE ip_adres = :ip AND data_nachala <= CAST(SYSTIMESTAMP AS TIMESTAMP)
      AND (data_okonchaniya IS NULL OR data_okonchaniya > CAST(SYSTIMESTAMP AS TIMESTAMP))
    ORDER BY id_blokirovki FETCH FIRST 1 ROW ONLY
"""


@app.context_processor
def navigation():
    return {"tables": TABLES, "reports": REPORTS, "csrf": session.setdefault("csrf", secrets.token_urlsafe(24))}


@app.before_request
def check_csrf():
    if request.method == "POST":
        token = session.get("csrf", "")
        if not token or not secrets.compare_digest(token.encode(), request.form.get("csrf", "").encode()):
            abort(400, "Обновите страницу и повторите действие.")


@app.template_filter()
def display(value):
    if value is None:
        return "—"
    if isinstance(value, datetime):
        return value.strftime("%d.%m.%Y %H:%M:%S")
    return value


@app.template_filter()
def form_value(value):
    if isinstance(value, datetime):
        return value.isoformat(timespec="milliseconds" if value.microsecond else "seconds")
    return "" if value is None else value


@app.get("/healthz")
def health():
    with pool.acquire() as conn, conn.cursor() as cursor:
        query(cursor, "SELECT 1 FROM dual")
    return "OK"


@app.get("/")
def home():
    return redirect(url_for("table_view", name="incident"))


@app.route("/demo-access", methods=["GET", "POST"])
def demo_access():
    supplied = request.form if request.method == "POST" else request.args
    ip = supplied.get("ip", DEMO_ADDRESS).strip()
    title = "Учебный вход"
    try:
        address = ipaddress.IPv4Address(ip)
        if address not in DEMO_NETWORK or address.packed[-1] in (0, 255):
            raise ValueError
    except ValueError:
        return render_template("demo.html", title=title, ip=ip, demo_password=DEMO_PASSWORD,
                               error="Укажите учебный IP от 192.0.2.1 до 192.0.2.254."), 400

    with pool.acquire() as conn, conn.cursor() as cursor:
        systems = query(cursor, """
            SELECT id_sistemy, nazvanie FROM sistema_zashchity WHERE status = 'ACTIVE'
            ORDER BY id_sistemy FETCH FIRST 1 ROW ONLY
        """)
        if request.method == "POST":
            if not systems:
                flash("Для ведения журнала нужна активная система защиты.", "error")
            else:
                cursor.execute("LOCK TABLE blokirovka_ip IN SHARE ROW EXCLUSIVE MODE")
                if query(cursor, ACTIVE_DEMO_BLOCK, ip=ip):
                    flash("Вход отклонён: IP заблокирован. Проверка пароля пропущена.", "error")
                else:
                    permitted = secrets.compare_digest(request.form.get("password", "").encode(), DEMO_PASSWORD.encode())
                    event = "Успешный вход" if permitted else "Неудачный вход"
                    cursor.execute("""
                        INSERT INTO zapis_zhurnala
                            (id_zapisi, data_vremya, id_sistemy, tip_sobytiya, ip_istochnika, rezultat, opisanie)
                        VALUES (seq_zapis.NEXTVAL, CAST(SYSTIMESTAMP AS TIMESTAMP),
                                :system_id, :event, :ip, 'LOGGED', 'Учебный вход из веб-интерфейса')
                    """, system_id=systems[0][0], event=event, ip=ip)
                    if permitted:
                        flash("Пароль верный. Доступ к учебному ресурсу разрешён.")
                    elif query(cursor, ACTIVE_DEMO_BLOCK, ip=ip):
                        flash("Критический порог превышен. Oracle заблокировал IP, вход отклонён.", "error")
                    else:
                        flash("Неверный учебный пароль. Попытка записана в журнал.", "error")
                conn.commit()
            return redirect(url_for("demo_access", ip=ip), code=303)

        blocks = query(cursor, ACTIVE_DEMO_BLOCK, ip=ip)
        attempts = query(cursor, """
            SELECT COUNT(*) FROM zapis_zhurnala
            WHERE ip_istochnika = :ip AND tip_sobytiya = 'Неудачный вход'
              AND data_vremya > CAST(SYSTIMESTAMP AS TIMESTAMP) - INTERVAL '1' HOUR
              AND data_vremya <= CAST(SYSTIMESTAMP AS TIMESTAMP)
        """, ip=ip)[0][0]
    return render_template("demo.html", title=title, ip=ip, attempts=attempts,
                           block_id=blocks[0][0] if blocks else None,
                           system=systems[0][1] if systems else None, demo_password=DEMO_PASSWORD)


@app.get("/data/<name>")
def table_view(name):
    table = TABLES.get(name) or abort(404)
    page = max(1, request.args.get("page", 1, type=int))
    with pool.acquire() as conn, conn.cursor() as cursor:
        total = query(cursor, f"SELECT COUNT(*) FROM {name}")[0][0]
        pages = max(1, ceil(total / PAGE_SIZE))
        if page > pages:
            abort(404)
        data = query(cursor, f"""
            SELECT {table.pk}, {', '.join(table.columns)} FROM {name}
            ORDER BY {table.pk} DESC OFFSET :row_offset ROWS FETCH NEXT :page_limit ROWS ONLY
        """, row_offset=(page - 1) * PAGE_SIZE, page_limit=PAGE_SIZE)
        references = {col: dict(choices_for(cursor, col)) for col in table.columns if col in FOREIGN_KEYS}
    rows = []
    for key, *values in data:
        cells = []
        for col, value in zip(table.columns, values):
            normalized = references.get(col, {}).get(value, value)
            badge = col in {"status", "rezultat"} and value in STATUSES
            if badge or col == "lozhnoe_srabatyvanie":
                normalized = STATUSES.get(value, value)
            cells.append((normalized, value.lower() if badge else ""))
        rows.append((key, cells))
    return render_template("table.html", active_table=name, title=table.title, total=total,
                           headers=[LABELS[col] for col in table.columns], rows=rows, page=page, pages=pages)


def parse_value(field, value):
    value = value.strip()
    if not value:
        if field["required"]:
            raise ValueError("Заполните это поле.")
        return None
    if field["select"]:
        for option, _ in field["options"]:
            if str(option) == value:
                return option
        raise ValueError("Выберите значение из списка.")
    if field["kind"] == "NUMBER":
        if not field["scale"]:
            return int(value)
        number = Decimal(value)
        if not number.is_finite() or number.as_tuple().exponent < -field["scale"]:
            raise ValueError("Введите число с допустимой точностью.")
        return number
    if field["kind"] == "DATE" or field["kind"].startswith("TIMESTAMP"):
        result = datetime.fromisoformat(value)
        if result.tzinfo is not None:
            raise ValueError("Укажите дату и время без часового пояса.")
        return result
    if field["name"] in {"ip_istochnika", "ip_adres"}:
        value = str(ipaddress.ip_address(value))
    if (len(value) > field["length"]
            or (field["byte_limit"] and len(value.encode()) > field["byte_limit"])):
        raise ValueError("Значение слишком длинное.")
    return value


def database_error(exception):
    code = exception.args[0].code
    return {
        1: "Запись с таким уникальным значением уже существует.",
        1400: "Заполните обязательные поля.",
        1438: "Число превышает допустимую точность.",
        2290: "Значения нарушают ограничение таблицы. Проверьте даты, суммы и допустимые значения.",
        2291: "Связанная запись больше не существует.",
        2292: "Удаление невозможно, пока на эту запись ссылаются другие строки.",
        12899: "Одно из значений слишком длинное.",
    }.get(code, "Oracle не удалось сохранить изменение.")


@app.route("/data/<name>/new", methods=["GET", "POST"])
@app.route("/data/<name>/<int:key>/edit", methods=["GET", "POST"])
def edit(name, key=None):
    table = TABLES.get(name) or abort(404)
    title = f"Запись № {key}" if key is not None else "Новая запись"
    errors = {}
    with pool.acquire() as conn, conn.cursor() as cursor:
        fields = fields_for(cursor, name)
        columns = [field["name"] for field in fields]
        values = dict(DEFAULTS.get(name, {}))
        if name == "zapis_zhurnala" and key is None and request.method == "GET":
            values["data_vremya"] = query(cursor, "SELECT CAST(SYSTIMESTAMP AS TIMESTAMP) FROM dual")[0][0]
        if key is not None:
            rows = query(cursor, f"SELECT {', '.join(columns)} FROM {name} WHERE {table.pk} = :id", id=key)
            if not rows:
                abort(404)
            values = dict(zip(columns, rows[0]))
        if request.method == "POST":
            previous = values
            values = {column: request.form.get(column, "") for column in columns}
            binds = {}
            for field in fields:
                column = field["name"]
                try:
                    parsed = parse_value(field, values[column])
                    old = previous.get(column)
                    if isinstance(old, datetime) and old.replace(microsecond=old.microsecond // 1000 * 1000) == parsed:
                        parsed = old
                    binds[column] = parsed
                except (ValueError, InvalidOperation):
                    errors[column] = "Проверьте формат и допустимое значение." if values[column].strip() else "Заполните это поле."
            if not errors:
                try:
                    cursor.setinputsizes(**{
                        field["name"]: oracledb.DB_TYPE_TIMESTAMP
                        for field in fields if field["kind"].startswith("TIMESTAMP")
                    })
                    if key is None:
                        placeholders = ", ".join(f":{column}" for column in columns)
                        cursor.execute(f"""
                            INSERT INTO {name} ({table.pk}, {', '.join(columns)})
                            VALUES ({table.sequence}.NEXTVAL, {placeholders})
                        """, binds)
                    else:
                        assignments = ", ".join(f"{column} = :{column}" for column in columns)
                        cursor.execute(f"UPDATE {name} SET {assignments} WHERE {table.pk} = :id", {**binds, "id": key})
                        if not cursor.rowcount:
                            abort(404)
                    conn.commit()
                except oracledb.DatabaseError as error:
                    conn.rollback()
                    errors["database"] = database_error(error)
                else:
                    flash("Запись сохранена.")
                    return redirect(url_for("table_view", name=name))
    return render_template("edit.html", active_table=name, title=title, group=table.title,
                           fields=fields, values=values, errors=errors, key=key)


@app.route("/data/<name>/<int:key>/delete", methods=["GET", "POST"])
def delete(name, key):
    table = TABLES.get(name) or abort(404)
    with pool.acquire() as conn, conn.cursor() as cursor:
        if request.method == "POST":
            try:
                cursor.execute(f"DELETE FROM {name} WHERE {table.pk} = :id", id=key)
                if not cursor.rowcount:
                    abort(404)
                conn.commit()
            except oracledb.DatabaseError as error:
                conn.rollback()
                return render_template("delete.html", active_table=name, group=table.title, key=key,
                                       title="Удаление записи", error=database_error(error)), 409
            flash("Запись удалена.")
            return redirect(url_for("table_view", name=name))
        if not query(cursor, f"SELECT 1 FROM {name} WHERE {table.pk} = :id", id=key):
            abort(404)
    return render_template("delete.html", active_table=name, group=table.title, key=key, title="Удаление записи")


@app.get("/reports/<key>")
def report_view(key):
    report = REPORTS.get(key) or abort(404)
    today = date.today()
    quarter = request.args.get("quarter", (today.month - 1) // 3 + 1, type=int)
    year = request.args.get("year", today.year, type=int)
    system_id = request.args.get("system", 0, type=int)
    target = request.args.get("target", "").strip()
    binds, systems = {}, []
    rows, error = None, None
    with pool.acquire() as conn, conn.cursor() as cursor:
        if key == "damage":
            if 1 <= quarter <= 4 and 1900 <= year <= 9998:
                binds = {"start_date": datetime(year, quarter * 3 - 2, 1),
                         "end_date": datetime(year + (quarter == 4), (quarter * 3) % 12 + 1, 1)}
            else:
                error = "Укажите год и квартал."
        if key in {"deflected", "false-positive"}:
            systems = choices_for(cursor, "id_sistemy")
            binds["system_id"] = system_id
        if key == "timeline":
            if len(target) > 100:
                error = "Введите имя узла или IP-адрес длиной до 100 символов."
            binds["target"] = target
        if not error and (key != "timeline" or target):
            rows = query(cursor, report.sql, **binds)
            if key in {"active", "timeline", "false-positive"}:
                rows = [(*row[:-1], STATUSES.get(row[-1], row[-1])) for row in rows]
    return render_template("report.html", active_report=key, title=report.title,
                           headers=report.columns, rows=rows, error=error, year=year, quarter=quarter,
                           target=target, systems=systems, system_id=system_id)
