import re
from datetime import datetime
from http.cookiejar import CookieJar
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, build_opener
from uuid import uuid4

from database import TABLES, create_pool, query
from reports import REPORTS

BASE = "http://127.0.0.1:8000"
browser = build_opener(HTTPCookieProcessor(CookieJar()))


def visit(path, form=None):
    data = urlencode(form).encode() if form is not None else None
    with browser.open(BASE + path, data=data, timeout=10) as response:
        return response.read().decode("utf-8")


def token(page):
    return re.search(r'name="csrf" value="([^"]+)"', page)[1]


assert visit("/healthz") == "OK"
for table, definition in TABLES.items():
    assert f"<h1>{definition.title}</h1>" in visit(f"/data/{table}"), table
    assert 'name="csrf"' in visit(f"/data/{table}/new"), table
assert "Страница 2" in visit("/data/zapis_zhurnala?page=2")

for key, definition in REPORTS.items():
    params = {"timeline": "?target=srv-web-01", "deflected": "?system=1",
              "false-positive": "?system=1"}.get(key, "")
    page = visit(f"/reports/{key}{params}")
    assert f"<h1>{definition.title}</h1>" in page, key
    assert "<table>" in page or "По выбранным условиям записей нет." in page, key

path = "/data/tip_incidenta"
original = "Smoke " + uuid4().hex
edited = original + " updated"
pool = create_pool()
with pool.acquire() as conn, conn.cursor() as cursor:
    try:
        try:
            visit(path + "/new", {"nazvanie": original})
            raise AssertionError("POST without CSRF accepted")
        except HTTPError as error:
            assert error.code == 400
        assert original in visit(path + "/new", {"csrf": token(visit(path + "/new")), "nazvanie": original})
        key = query(cursor, "SELECT id_tipa FROM tip_incidenta WHERE nazvanie = :name", name=original)[0][0]
        url = f"{path}/{key}"
        assert edited in visit(url + "/edit", {"csrf": token(visit(url + "/edit")), "nazvanie": edited})
        confirmation = visit(url + "/delete")
        assert query(cursor, "SELECT nazvanie FROM tip_incidenta WHERE id_tipa = :id", id=key) == [(edited,)]
        assert "Запись удалена." in visit(url + "/delete", {"csrf": token(confirmation)})
        assert not query(cursor, "SELECT nazvanie FROM tip_incidenta WHERE id_tipa = :id", id=key)
    finally:
        cursor.execute("DELETE FROM tip_incidenta WHERE nazvanie IN (:original, :edited)", original=original, edited=edited)
        conn.commit()

path = "/data/zapis_zhurnala"
with pool.acquire() as conn, conn.cursor() as cursor:
    system = query(cursor, "SELECT MIN(id_sistemy) FROM sistema_zashchity")[0][0]
    timestamp = datetime(2025, 2, 3, 4, 5, 6, 123456)
    entry = {"data_vremya": timestamp.isoformat(), "id_sistemy": system,
             "tip_sobytiya": "Успешный вход", "rezultat": "LOGGED",
             "lozhnoe_srabatyvanie": "N", "opisanie": original}
    try:
        page = visit(path + "/new")
        assert re.search(r'type="datetime-local"[^>]+value="[0-9]', page)
        assert "Запись сохранена." in visit(path + "/new", {**entry, "csrf": token(page)})
        lookup = "SELECT id_zapisi, data_vremya FROM zapis_zhurnala WHERE opisanie = :text"
        key, stored = query(cursor, lookup, text=original)[0]
        assert stored == timestamp
        url = f"{path}/{key}/edit"
        page = visit(url)
        displayed = timestamp.isoformat(timespec="milliseconds")
        assert displayed in page
        assert "Запись сохранена." in visit(url, {
            **entry, "data_vremya": displayed, "opisanie": edited, "csrf": token(page),
        })
        assert query(cursor, lookup, text=edited) == [(key, timestamp)]
    finally:
        cursor.execute("DELETE FROM zapis_zhurnala WHERE opisanie IN (:original, :edited)", original=original, edited=edited)
        conn.commit()

path = "/demo-access"
ip = "192.0.2.247"
with pool.acquire() as conn, conn.cursor() as cursor:
    events = "SELECT COUNT(*) FROM zapis_zhurnala WHERE ip_istochnika = :ip"
    blocks = "SELECT COUNT(*) FROM blokirovka_ip WHERE ip_adres = :ip"
    assert query(cursor, events, ip=ip) == [(0,)]
    assert query(cursor, blocks, ip=ip) == [(0,)]
    try:
        assert "Доступ к учебному ресурсу разрешён" in visit(path, {
            "csrf": token(visit(path)), "ip": ip, "password": "Demo61!",
        })
        cursor.execute("""
            INSERT INTO zapis_zhurnala
                (id_zapisi, data_vremya, id_sistemy, tip_sobytiya, ip_istochnika, rezultat, opisanie)
            SELECT seq_zapis.NEXTVAL, CAST(SYSTIMESTAMP AS TIMESTAMP), :system_id,
                   'Неудачный вход', :ip, 'LOGGED', 'Временный сценарий проверки'
            FROM (SELECT LEVEL FROM dual CONNECT BY LEVEL <= 10)
        """, system_id=system, ip=ip)
        conn.commit()
        assert query(cursor, blocks, ip=ip) == [(0,)]
        demo_page = visit(f"{path}?ip={ip}")
        assert "<strong>10</strong>" in demo_page and "IP доступен" in demo_page
        result = visit(path, {"csrf": token(demo_page), "ip": ip, "password": "wrong"})
        assert "<strong>11</strong>" in result and "Критический порог превышен" in result
        assert query(cursor, blocks, ip=ip) == [(1,)]
        result = visit(path, {"csrf": token(result), "ip": ip, "password": "Demo61!"})
        assert "Проверка пароля пропущена" in result and "Запись о блокировке" in result
        assert query(cursor, events, ip=ip) == [(12,)]
        assert query(cursor, blocks, ip=ip) == [(1,)]
    finally:
        cursor.execute("DELETE FROM blokirovka_ip WHERE ip_adres = :ip", ip=ip)
        cursor.execute("DELETE FROM zapis_zhurnala WHERE ip_istochnika = :ip", ip=ip)
        conn.commit()

print("OK: 12 tables, 8 reports, CRUD, and demo access denied at 11 failures")
