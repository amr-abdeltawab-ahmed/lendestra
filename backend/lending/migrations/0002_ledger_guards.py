"""Guards that hold whatever the application does: entries balance, and what is written stays."""

from django.db import migrations

FORWARD = """
CREATE FUNCTION lendestra_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'ledger rows are never changed or deleted' USING ERRCODE = 'integrity_constraint_violation';
END $$;

CREATE TRIGGER posting_immutable BEFORE UPDATE OR DELETE ON lending_posting
    FOR EACH ROW EXECUTE FUNCTION lendestra_immutable();
CREATE TRIGGER entry_immutable BEFORE UPDATE OR DELETE ON lending_entry
    FOR EACH ROW EXECUTE FUNCTION lendestra_immutable();

CREATE FUNCTION lendestra_entry_balances() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF (SELECT SUM(amount) FROM lending_posting WHERE entry_id = NEW.entry_id) <> 0 THEN
        RAISE EXCEPTION 'entry % does not balance', NEW.entry_id USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    RETURN NULL;
END $$;

-- Checked at commit, when all sides of the entry are there.
CREATE CONSTRAINT TRIGGER entry_balances AFTER INSERT ON lending_posting
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lendestra_entry_balances();
"""

BACKWARD = """
DROP TRIGGER posting_immutable ON lending_posting;
DROP TRIGGER entry_immutable ON lending_entry;
DROP TRIGGER entry_balances ON lending_posting;
DROP FUNCTION lendestra_immutable();
DROP FUNCTION lendestra_entry_balances();
"""


class Migration(migrations.Migration):
    dependencies = [("lending", "0001_initial")]
    operations = [migrations.RunSQL(FORWARD, BACKWARD)]
