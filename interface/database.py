import os
from dataclasses import dataclass
from pathlib import Path

import oracledb


@dataclass(frozen=True)
class Table:
    title: str
    pk: str
    sequence: str
    columns: tuple[str, ...]


TABLES = {
    "incident": Table("Инциденты", "id_incidenta", "seq_incident", ("nazvanie", "status", "id_urovnya", "data_obnaruzheniya", "id_analitika")),
    "zapis_zhurnala": Table("Журнал аудита", "id_zapisi", "seq_zapis", ("data_vremya", "tip_sobytiya", "ip_istochnika", "id_uzla", "id_sistemy", "rezultat", "lozhnoe_srabatyvanie")),
    "ugroza": Table("Угрозы", "id_ugrozy", "seq_ugroza", ("nazvanie", "id_tipa_ugrozy", "opisanie")),
    "sistema_zashchity": Table("Системы защиты", "id_sistemy", "seq_sistema", ("nazvanie", "id_tipa_sz", "proizvoditel", "versiya", "status")),
    "uzel": Table("Узлы", "id_uzla", "seq_uzel", ("imya_hosta", "ip_adres", "naznachenie")),
    "analitik": Table("Аналитики", "id_analitika", "seq_analitik", ("fio", "dolzhnost", "email", "telefon")),
    "meropriyatie": Table("Мероприятия", "id_meropriyatiya", "seq_meropriyatie", ("nazvanie", "tip", "data_planovaya", "id_analitika", "status")),
    "blokirovka_ip": Table("Блокировки IP", "id_blokirovki", "seq_blokirovka", ("ip_adres", "data_nachala", "data_okonchaniya", "prichina")),
    "tip_incidenta": Table("Типы инцидентов", "id_tipa", "seq_tip_incidenta", ("nazvanie",)),
    "uroven_kritichnosti": Table("Уровни критичности", "id_urovnya", "seq_uroven", ("nazvanie", "ves")),
    "tip_ugrozy": Table("Типы угроз", "id_tipa_ugrozy", "seq_tip_ugrozy", ("nazvanie",)),
    "tip_sistemy_zashchity": Table("Типы систем защиты", "id_tipa_sz", "seq_tip_sz", ("nazvanie",)),
}

LABELS = {
    "nazvanie": "Название", "opisanie": "Описание", "status": "Статус",
    "id_analitika": "Аналитик", "id_urovnya": "Критичность", "id_tipa": "Тип инцидента",
    "id_ugrozy": "Угроза", "id_tipa_ugrozy": "Тип угрозы", "id_incidenta": "Инцидент",
    "id_uzla": "Узел", "id_sistemy": "Система защиты", "id_tipa_sz": "Тип системы",
    "data_obnaruzheniya": "Обнаружен", "data_reakcii": "Время реакции", "data_zakrytiya": "Закрыт",
    "istochnik": "Источник", "ushcherb_dannye": "Ущерб от потери данных, у. е.",
    "ushcherb_prostoy": "Ущерб от простоя, у. е.", "ushcherb_reputaciya": "Репутационный ущерб, у. е.",
    "data_vremya": "Дата и время", "tip_sobytiya": "Событие", "ip_istochnika": "IP источника",
    "rezultat": "Результат", "lozhnoe_srabatyvanie": "Ложное срабатывание",
    "fio": "ФИО", "dolzhnost": "Должность", "email": "Электронная почта", "telefon": "Телефон",
    "imya_hosta": "Имя узла", "ip_adres": "IP-адрес", "naznachenie": "Назначение",
    "proizvoditel": "Производитель", "versiya": "Версия", "data_vvoda": "Введена в эксплуатацию",
    "tip": "Вид мероприятия", "data_planovaya": "Плановая дата", "data_fakticheskaya": "Фактическая дата",
    "data_nachala": "Начало", "data_okonchaniya": "Окончание", "prichina": "Причина", "ves": "Вес",
}

FOREIGN_KEYS = {
    "id_analitika": ("analitik", "fio"), "id_urovnya": ("uroven_kritichnosti", "nazvanie"),
    "id_tipa": ("tip_incidenta", "nazvanie"), "id_ugrozy": ("ugroza", "nazvanie"),
    "id_tipa_ugrozy": ("tip_ugrozy", "nazvanie"), "id_incidenta": ("incident", "nazvanie"),
    "id_uzla": ("uzel", "imya_hosta"), "id_sistemy": ("sistema_zashchity", "nazvanie"),
    "id_tipa_sz": ("tip_sistemy_zashchity", "nazvanie"),
}

STATUSES = {
    "NEW": "Новый", "IN_WORK": "В работе", "CLOSED": "Закрыт",
    "ACTIVE": "Активна", "DISABLED": "Отключена", "PLANNED": "Запланировано",
    "DONE": "Выполнено", "CANCELLED": "Отменено", "BLOCKED": "Отражено",
    "MISSED": "Пропущено", "LOGGED": "Зафиксировано", "Y": "Да", "N": "Нет",
}

STATUS_OPTIONS = {
    "incident": ("NEW", "IN_WORK", "CLOSED"),
    "sistema_zashchity": ("ACTIVE", "DISABLED"),
    "meropriyatie": ("PLANNED", "DONE", "CANCELLED"),
}

CHOICES = {
    "istochnik": ("Внутренний", "Внешний", "Целевая атака"),
    "tip_sobytiya": ("Неудачный вход", "Успешный вход", "Сканирование портов", "Вредоносный файл",
                    "Подозрительный трафик", "Эксплуатация уязвимости", "Утечка данных"),
    "rezultat": ("BLOCKED", "MISSED", "LOGGED"),
    "lozhnoe_srabatyvanie": ("Y", "N"),
    "tip": ("Обновление ПО", "Обучение сотрудников", "Аудит ИБ", "Тестирование на проникновение"),
}

DEFAULTS = {
    "incident": {"status": "NEW", "ushcherb_dannye": 0, "ushcherb_prostoy": 0, "ushcherb_reputaciya": 0},
    "sistema_zashchity": {"status": "ACTIVE"},
    "meropriyatie": {"status": "PLANNED"},
    "zapis_zhurnala": {"rezultat": "LOGGED", "lozhnoe_srabatyvanie": "N"},
}

def create_pool():
    return oracledb.create_pool(
        user=os.environ["ORACLE_USER"],
        password=Path("/run/secrets/oracle-password").read_text(encoding="utf-8").strip(),
        dsn=os.environ["ORACLE_DSN"],
        min=1, max=4, increment=1,
    )


def query(cursor, sql, **binds):
    cursor.execute(sql, binds)
    return cursor.fetchall()


def choices_for(cursor, column):
    related, label = FOREIGN_KEYS[column]
    pk = TABLES[related].pk
    return query(cursor, f"SELECT {pk}, {label} FROM {related} ORDER BY {label}, {pk}")


def fields_for(cursor, name):
    rows = query(cursor, """
        SELECT column_name, data_type, nullable, char_length, data_scale, char_used, data_length
        FROM user_tab_columns WHERE table_name = :name ORDER BY column_id
    """, name=name.upper())
    fields = []
    for column, kind, nullable, length, scale, char_used, byte_length in rows:
        column = column.lower()
        if column == TABLES[name].pk:
            continue
        choices = STATUS_OPTIONS.get(name, ()) if column == "status" else CHOICES.get(column, ())
        options = [(value, STATUSES.get(value, value)) for value in choices]
        if column in FOREIGN_KEYS:
            options = [(value, f"{label} (#{value})") for value, label in choices_for(cursor, column)]
        fields.append({
            "name": column, "label": LABELS[column], "kind": kind,
            "required": nullable == "N", "length": length, "scale": scale,
            "byte_limit": byte_length if char_used == "B" else None,
            "options": options, "select": bool(choices) or column in FOREIGN_KEYS,
        })
    return fields
