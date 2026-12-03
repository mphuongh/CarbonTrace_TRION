-- Extension for an isolated experiment schema. The historical SQL baseline is unchanged.
ALTER TABLE audit_log DROP CONSTRAINT audit_log_action_check;
ALTER TABLE audit_log ADD CHECK (action IN ('issue', 'retire', 'transfer'));
CREATE TABLE project_holder (
    project_id text NOT NULL REFERENCES project(id),
    holder text NOT NULL,
    balance bigint NOT NULL CHECK (balance >= 0),
    PRIMARY KEY (project_id, holder)
);

CREATE FUNCTION apply_lifecycle(p text, operation text, k text, qty bigint)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path FROM CURRENT
AS $$
DECLARE
    actor text := current_setting('role');
    owner_name text := 'ctw5_holder';
    destination text := 'ctw5_receiver';
    snapshot project%ROWTYPE;
BEGIN
    IF qty <= 0 THEN
        RAISE EXCEPTION USING ERRCODE = '23514', MESSAGE = 'non-positive amount';
    END IF;

    SELECT * INTO STRICT snapshot FROM project WHERE id = p FOR UPDATE;

    IF operation = 'issue' THEN
        IF actor <> 'ctw5_issuer' THEN
            RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'issuer role required';
        END IF;
        IF snapshot.issued + qty > snapshot.quota THEN
            RAISE EXCEPTION USING ERRCODE = '23514', MESSAGE = 'over quota';
        END IF;
        UPDATE project SET issued = issued + qty WHERE id = p;
        UPDATE project_holder SET balance = balance + qty WHERE project_id = p AND holder = owner_name;
    ELSIF operation IN ('transfer', 'retire') THEN
        IF actor NOT IN (owner_name, destination) OR (operation = 'transfer' AND actor <> owner_name) THEN
            RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'holder role required';
        END IF;
        UPDATE project_holder SET balance = balance - qty
        WHERE project_id = p AND holder = actor AND balance >= qty;
        IF NOT FOUND THEN
            RAISE EXCEPTION USING ERRCODE = '23514', MESSAGE = 'insufficient holder balance';
        END IF;
        IF operation = 'retire' THEN
            UPDATE project SET retired = retired + qty WHERE id = p;
        ELSE
            UPDATE project_holder SET balance = balance + qty
            WHERE project_id = p AND holder = destination;
        END IF;
    ELSE
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'unknown operation';
    END IF;

    INSERT INTO audit_log(operation_id, project_id, actor, action, amount)
    VALUES (k, p, actor, operation, qty);
END
$$;
