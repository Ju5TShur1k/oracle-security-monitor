from dataclasses import dataclass


@dataclass(frozen=True)
class Report:
    title: str
    columns: tuple[str, ...]
    sql: str


REPORTS = {
    "active": Report("Активные инциденты",
        ("Инцидент", "Критичность", "Обнаружен", "Аналитик", "Статус"), """
        SELECT i.nazvanie, k.nazvanie, i.data_obnaruzheniya, a.fio, i.status
        FROM incident i
        JOIN uroven_kritichnosti k ON k.id_urovnya = i.id_urovnya
        LEFT JOIN analitik a ON a.id_analitika = i.id_analitika
        WHERE i.status <> 'CLOSED'
        ORDER BY k.ves DESC, i.data_obnaruzheniya DESC, i.id_incidenta
    """),
    "damage": Report("Ущерб за квартал",
        ("Тип угрозы", "Инцидентов", "Потеря данных", "Простой", "Репутационный вред", "Всего, у. е."), """
        SELECT t.nazvanie, COUNT(*), SUM(i.ushcherb_dannye), SUM(i.ushcherb_prostoy),
               SUM(i.ushcherb_reputaciya),
               SUM(i.ushcherb_dannye + i.ushcherb_prostoy + i.ushcherb_reputaciya)
        FROM incident i
        JOIN ugroza u ON u.id_ugrozy = i.id_ugrozy
        JOIN tip_ugrozy t ON t.id_tipa_ugrozy = u.id_tipa_ugrozy
        WHERE i.data_obnaruzheniya >= :start_date AND i.data_obnaruzheniya < :end_date
        GROUP BY t.id_tipa_ugrozy, t.nazvanie
        ORDER BY 6 DESC, 1
    """),
    "deflected": Report("Отражённые попытки атак",
        ("Система защиты", "Тип системы", "Отражено"), """
        SELECT s.nazvanie, t.nazvanie, COUNT(z.id_zapisi)
        FROM sistema_zashchity s
        JOIN tip_sistemy_zashchity t ON t.id_tipa_sz = s.id_tipa_sz
        LEFT JOIN zapis_zhurnala z ON z.id_sistemy = s.id_sistemy
           AND z.rezultat = 'BLOCKED' AND z.lozhnoe_srabatyvanie = 'N'
           AND z.tip_sobytiya <> 'Успешный вход'
        WHERE (:system_id = 0 OR s.id_sistemy = :system_id)
        GROUP BY s.id_sistemy, s.nazvanie, t.nazvanie
        ORDER BY 3 DESC, 1
    """),
    "timeline": Report("Хронология по серверу или IP",
        ("Дата и время", "Событие", "IP источника", "Узел", "IP узла", "Система", "Результат"), """
        SELECT z.data_vremya, z.tip_sobytiya, z.ip_istochnika, u.imya_hosta, u.ip_adres,
               s.nazvanie, z.rezultat
        FROM zapis_zhurnala z
        JOIN sistema_zashchity s ON s.id_sistemy = z.id_sistemy
        LEFT JOIN uzel u ON u.id_uzla = z.id_uzla
        WHERE LOWER(u.imya_hosta) = LOWER(:target) OR LOWER(u.ip_adres) = LOWER(:target)
           OR LOWER(z.ip_istochnika) = LOWER(:target)
        ORDER BY z.data_vremya, z.id_zapisi
    """),
    "false-positive": Report("Ложные срабатывания",
        ("Дата и время", "Система защиты", "Событие", "IP источника", "Результат"), """
        SELECT z.data_vremya, s.nazvanie, z.tip_sobytiya, z.ip_istochnika, z.rezultat
        FROM zapis_zhurnala z
        JOIN sistema_zashchity s ON s.id_sistemy = z.id_sistemy
        WHERE z.lozhnoe_srabatyvanie = 'Y' AND (:system_id = 0 OR s.id_sistemy = :system_id)
        ORDER BY z.data_vremya DESC, z.id_zapisi DESC
    """),
    "response": Report("Среднее время реакции",
        ("Инцидентов с реакцией", "Среднее время, мин."), """
        SELECT COUNT(*), ROUND(AVG((data_reakcii - data_obnaruzheniya) * 1440), 2)
        FROM incident WHERE data_reakcii IS NOT NULL
    """),
    "source": Report("Инциденты по источникам",
        ("Источник", "Инцидентов"), """
        SELECT istochnik, COUNT(*) FROM incident GROUP BY istochnik ORDER BY 2 DESC, 1
    """),
    "next-month": Report("План на следующий месяц",
        ("Мероприятие", "Тип", "Дата", "Ответственный"), """
        SELECT m.nazvanie, m.tip, m.data_planovaya, a.fio
        FROM meropriyatie m JOIN analitik a ON a.id_analitika = m.id_analitika
        WHERE m.status = 'PLANNED'
          AND m.data_planovaya >= ADD_MONTHS(TRUNC(CURRENT_DATE, 'MM'), 1)
          AND m.data_planovaya < ADD_MONTHS(TRUNC(CURRENT_DATE, 'MM'), 2)
        ORDER BY m.data_planovaya, m.id_meropriyatiya
    """),
}
