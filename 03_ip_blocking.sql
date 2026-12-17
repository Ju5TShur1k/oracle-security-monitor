CREATE OR REPLACE TRIGGER kp_ib.trg_zapis_blokirovka_ip
FOR INSERT ON kp_ib.zapis_zhurnala
COMPOUND TRIGGER
    TYPE t_addresses IS TABLE OF BOOLEAN INDEX BY VARCHAR2(45);
    g_addresses t_addresses;

    AFTER EACH ROW IS
    BEGIN
        IF :NEW.tip_sobytiya = 'Неудачный вход' AND :NEW.ip_istochnika IS NOT NULL THEN
            g_addresses(:NEW.ip_istochnika) := TRUE;
        END IF;
    END AFTER EACH ROW;

    AFTER STATEMENT IS
        v_ip kp_ib.blokirovka_ip.ip_adres%TYPE;
        v_now TIMESTAMP;
    BEGIN
        v_ip := g_addresses.FIRST;
        IF v_ip IS NOT NULL THEN
            -- Serialize the check and insert so concurrent sessions cannot create duplicate blocks.
            LOCK TABLE kp_ib.blokirovka_ip IN SHARE ROW EXCLUSIVE MODE;
            v_now := CAST(SYSTIMESTAMP AS TIMESTAMP);

            WHILE v_ip IS NOT NULL LOOP
                INSERT INTO kp_ib.blokirovka_ip (id_blokirovki, ip_adres, data_nachala, prichina)
                SELECT kp_ib.seq_blokirovka.NEXTVAL, v_ip, v_now, 'Более 10 неудачных входов за час'
                FROM dual
                WHERE NOT EXISTS (
                    SELECT 1
                    FROM kp_ib.blokirovka_ip
                    WHERE ip_adres = v_ip
                      AND data_nachala <= v_now
                      AND (data_okonchaniya IS NULL OR data_okonchaniya > v_now)
                )
                AND (
                    SELECT COUNT(*)
                    FROM kp_ib.zapis_zhurnala
                    WHERE ip_istochnika = v_ip
                      AND tip_sobytiya = 'Неудачный вход'
                      AND data_vremya > v_now - INTERVAL '1' HOUR
                      AND data_vremya <= v_now
                ) > 10;

                v_ip := g_addresses.NEXT(v_ip);
            END LOOP;
        END IF;
    END AFTER STATEMENT;
END trg_zapis_blokirovka_ip;
/
