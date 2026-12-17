-- =====================================================================
--  Курсовой проект, вариант 61: Борьба с угрозами информационной безопасности
--  Версия 3: 12 таблиц (8 основных, 4 справочника).
--  СУБД: Oracle. Импорт: SQL Developer Data Modeler -> File -> Import -> DDL File
-- =====================================================================

-- ---------- Справочники ----------

CREATE TABLE tip_incidenta (
    id_tipa     NUMBER(10)     NOT NULL,
    nazvanie    VARCHAR2(100)  NOT NULL,
    CONSTRAINT tip_incidenta_pk PRIMARY KEY (id_tipa),
    CONSTRAINT tip_incidenta_uk UNIQUE (nazvanie)
);

CREATE TABLE uroven_kritichnosti (
    id_urovnya  NUMBER(10)     NOT NULL,
    nazvanie    VARCHAR2(50)   NOT NULL,
    ves         NUMBER(2)      NOT NULL,
    CONSTRAINT uroven_kritichnosti_pk PRIMARY KEY (id_urovnya),
    CONSTRAINT uroven_kritichnosti_uk UNIQUE (nazvanie),
    CONSTRAINT uroven_ves_ck CHECK (ves BETWEEN 1 AND 10)
);

CREATE TABLE tip_ugrozy (
    id_tipa_ugrozy  NUMBER(10)     NOT NULL,
    nazvanie        VARCHAR2(100)  NOT NULL,
    CONSTRAINT tip_ugrozy_pk PRIMARY KEY (id_tipa_ugrozy),
    CONSTRAINT tip_ugrozy_uk UNIQUE (nazvanie)
);

CREATE TABLE tip_sistemy_zashchity (
    id_tipa_sz  NUMBER(10)     NOT NULL,
    nazvanie    VARCHAR2(100)  NOT NULL,
    CONSTRAINT tip_sistemy_zashchity_pk PRIMARY KEY (id_tipa_sz),
    CONSTRAINT tip_sistemy_zashchity_uk UNIQUE (nazvanie)
);

-- ---------- Основные сущности ----------

CREATE TABLE analitik (
    id_analitika  NUMBER(10)     NOT NULL,
    fio           VARCHAR2(200)  NOT NULL,
    dolzhnost     VARCHAR2(100),
    email         VARCHAR2(100),
    telefon       VARCHAR2(20),
    CONSTRAINT analitik_pk PRIMARY KEY (id_analitika),
    CONSTRAINT analitik_email_uk UNIQUE (email)
);

CREATE TABLE ugroza (
    id_ugrozy       NUMBER(10)      NOT NULL,
    nazvanie        VARCHAR2(200)   NOT NULL,
    opisanie        VARCHAR2(1000),
    id_tipa_ugrozy  NUMBER(10)      NOT NULL,
    CONSTRAINT ugroza_pk PRIMARY KEY (id_ugrozy)
);

CREATE TABLE uzel (
    id_uzla      NUMBER(10)     NOT NULL,
    imya_hosta   VARCHAR2(100)  NOT NULL,
    ip_adres     VARCHAR2(45)   NOT NULL,
    naznachenie  VARCHAR2(200),
    CONSTRAINT uzel_pk PRIMARY KEY (id_uzla),
    CONSTRAINT uzel_ip_uk UNIQUE (ip_adres)
);

CREATE TABLE sistema_zashchity (
    id_sistemy    NUMBER(10)     NOT NULL,
    nazvanie      VARCHAR2(200)  NOT NULL,
    id_tipa_sz    NUMBER(10)     NOT NULL,
    proizvoditel  VARCHAR2(100),
    versiya       VARCHAR2(50),
    data_vvoda    DATE,
    status        VARCHAR2(10)   DEFAULT 'ACTIVE' NOT NULL,
    CONSTRAINT sistema_zashchity_pk PRIMARY KEY (id_sistemy),
    CONSTRAINT sistema_status_ck CHECK (status IN ('ACTIVE', 'DISABLED'))
);

CREATE TABLE incident (
    id_incidenta        NUMBER(10)      NOT NULL,
    nazvanie            VARCHAR2(200)   NOT NULL,
    opisanie            VARCHAR2(1000),
    id_tipa             NUMBER(10)      NOT NULL,
    id_urovnya          NUMBER(10)      NOT NULL,
    istochnik           VARCHAR2(30)    NOT NULL,
    id_ugrozy           NUMBER(10)      NOT NULL,
    id_analitika        NUMBER(10),
    data_obnaruzheniya  DATE            NOT NULL,
    data_reakcii        DATE,
    data_zakrytiya      DATE,
    status              VARCHAR2(10)    DEFAULT 'NEW' NOT NULL,
    ushcherb_dannye     NUMBER(12,2)    DEFAULT 0 NOT NULL,
    ushcherb_prostoy    NUMBER(12,2)    DEFAULT 0 NOT NULL,
    ushcherb_reputaciya NUMBER(12,2)    DEFAULT 0 NOT NULL,
    CONSTRAINT incident_pk PRIMARY KEY (id_incidenta),
    CONSTRAINT incident_istochnik_ck CHECK (istochnik IN ('Внутренний', 'Внешний', 'Целевая атака')),
    CONSTRAINT incident_status_ck CHECK (status IN ('NEW', 'IN_WORK', 'CLOSED')),
    CONSTRAINT incident_reakciya_ck CHECK (data_reakcii IS NULL OR data_reakcii >= data_obnaruzheniya),
    CONSTRAINT incident_zakrytie_ck CHECK (data_zakrytiya IS NULL OR data_zakrytiya >= data_obnaruzheniya),
    CONSTRAINT incident_ushcherb_ck CHECK (ushcherb_dannye >= 0 AND ushcherb_prostoy >= 0 AND ushcherb_reputaciya >= 0)
);

CREATE TABLE zapis_zhurnala (
    id_zapisi             NUMBER(12)      NOT NULL,
    data_vremya           TIMESTAMP       NOT NULL,
    id_sistemy            NUMBER(10)      NOT NULL,
    tip_sobytiya          VARCHAR2(60)    NOT NULL,
    ip_istochnika         VARCHAR2(45),
    id_uzla               NUMBER(10),
    rezultat              VARCHAR2(10)    NOT NULL,
    lozhnoe_srabatyvanie  CHAR(1)         DEFAULT 'N' NOT NULL,
    opisanie              VARCHAR2(1000),
    id_incidenta          NUMBER(10),
    CONSTRAINT zapis_zhurnala_pk PRIMARY KEY (id_zapisi),
    CONSTRAINT zapis_tip_ck CHECK (tip_sobytiya IN ('Неудачный вход', 'Успешный вход', 'Сканирование портов', 'Вредоносный файл', 'Подозрительный трафик', 'Эксплуатация уязвимости', 'Утечка данных')),
    CONSTRAINT zapis_rezultat_ck CHECK (rezultat IN ('BLOCKED', 'MISSED', 'LOGGED')),
    CONSTRAINT zapis_lozhnoe_ck CHECK (lozhnoe_srabatyvanie IN ('Y', 'N'))
);

CREATE TABLE meropriyatie (
    id_meropriyatiya   NUMBER(10)      NOT NULL,
    nazvanie           VARCHAR2(200)   NOT NULL,
    opisanie           VARCHAR2(1000),
    tip                VARCHAR2(60)    NOT NULL,
    id_analitika       NUMBER(10)      NOT NULL,
    data_planovaya     DATE            NOT NULL,
    data_fakticheskaya DATE,
    status             VARCHAR2(10)    DEFAULT 'PLANNED' NOT NULL,
    CONSTRAINT meropriyatie_pk PRIMARY KEY (id_meropriyatiya),
    CONSTRAINT meropriyatie_tip_ck CHECK (tip IN ('Обновление ПО', 'Обучение сотрудников', 'Аудит ИБ', 'Тестирование на проникновение')),
    CONSTRAINT meropriyatie_status_ck CHECK (status IN ('PLANNED', 'DONE', 'CANCELLED'))
);

CREATE TABLE blokirovka_ip (
    id_blokirovki     NUMBER(10)     NOT NULL,
    ip_adres          VARCHAR2(45)   NOT NULL,
    data_nachala      TIMESTAMP      NOT NULL,
    data_okonchaniya  TIMESTAMP,
    prichina          VARCHAR2(500)  NOT NULL,
    id_sistemy        NUMBER(10),
    CONSTRAINT blokirovka_ip_pk PRIMARY KEY (id_blokirovki),
    CONSTRAINT blokirovka_daty_ck CHECK (data_okonchaniya IS NULL OR data_okonchaniya > data_nachala)
);

-- ---------- Последовательности (заполнение первичных ключей) ----------

CREATE SEQUENCE seq_tip_incidenta START WITH 1 INCREMENT BY 1 NOCACHE;   -- tip_incidenta.id_tipa
CREATE SEQUENCE seq_uroven START WITH 1 INCREMENT BY 1 NOCACHE;   -- uroven_kritichnosti.id_urovnya
CREATE SEQUENCE seq_tip_ugrozy START WITH 1 INCREMENT BY 1 NOCACHE;   -- tip_ugrozy.id_tipa_ugrozy
CREATE SEQUENCE seq_tip_sz START WITH 1 INCREMENT BY 1 NOCACHE;   -- tip_sistemy_zashchity.id_tipa_sz
CREATE SEQUENCE seq_analitik START WITH 1 INCREMENT BY 1 NOCACHE;   -- analitik.id_analitika
CREATE SEQUENCE seq_ugroza START WITH 1 INCREMENT BY 1 NOCACHE;   -- ugroza.id_ugrozy
CREATE SEQUENCE seq_uzel START WITH 1 INCREMENT BY 1 NOCACHE;   -- uzel.id_uzla
CREATE SEQUENCE seq_sistema START WITH 1 INCREMENT BY 1 NOCACHE;   -- sistema_zashchity.id_sistemy
CREATE SEQUENCE seq_incident START WITH 1 INCREMENT BY 1 NOCACHE;   -- incident.id_incidenta
CREATE SEQUENCE seq_zapis START WITH 1 INCREMENT BY 1 NOCACHE;   -- zapis_zhurnala.id_zapisi
CREATE SEQUENCE seq_meropriyatie START WITH 1 INCREMENT BY 1 NOCACHE;   -- meropriyatie.id_meropriyatiya
CREATE SEQUENCE seq_blokirovka START WITH 1 INCREMENT BY 1 NOCACHE;   -- blokirovka_ip.id_blokirovki

-- ---------- Внешние ключи ----------

ALTER TABLE ugroza ADD CONSTRAINT ugroza_tip_fk
    FOREIGN KEY (id_tipa_ugrozy) REFERENCES tip_ugrozy (id_tipa_ugrozy);

ALTER TABLE sistema_zashchity ADD CONSTRAINT sistema_tip_fk
    FOREIGN KEY (id_tipa_sz) REFERENCES tip_sistemy_zashchity (id_tipa_sz);

ALTER TABLE incident ADD CONSTRAINT incident_tip_fk
    FOREIGN KEY (id_tipa) REFERENCES tip_incidenta (id_tipa);

ALTER TABLE incident ADD CONSTRAINT incident_uroven_fk
    FOREIGN KEY (id_urovnya) REFERENCES uroven_kritichnosti (id_urovnya);

ALTER TABLE incident ADD CONSTRAINT incident_ugroza_fk
    FOREIGN KEY (id_ugrozy) REFERENCES ugroza (id_ugrozy);

ALTER TABLE incident ADD CONSTRAINT incident_analitik_fk
    FOREIGN KEY (id_analitika) REFERENCES analitik (id_analitika);

ALTER TABLE zapis_zhurnala ADD CONSTRAINT zapis_sistema_fk
    FOREIGN KEY (id_sistemy) REFERENCES sistema_zashchity (id_sistemy);

ALTER TABLE zapis_zhurnala ADD CONSTRAINT zapis_uzel_fk
    FOREIGN KEY (id_uzla) REFERENCES uzel (id_uzla);

ALTER TABLE zapis_zhurnala ADD CONSTRAINT zapis_incident_fk
    FOREIGN KEY (id_incidenta) REFERENCES incident (id_incidenta);

ALTER TABLE meropriyatie ADD CONSTRAINT meropriyatie_analitik_fk
    FOREIGN KEY (id_analitika) REFERENCES analitik (id_analitika);

ALTER TABLE blokirovka_ip ADD CONSTRAINT blokirovka_sistema_fk
    FOREIGN KEY (id_sistemy) REFERENCES sistema_zashchity (id_sistemy);
