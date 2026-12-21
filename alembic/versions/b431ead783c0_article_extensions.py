"""One matching extension per article, checked at transaction commit."""
from alembic import op

revision = "b431ead783c0"
down_revision = "a152d347ac01"
branch_labels = None
depends_on = None

TABLES = {
    "CHARACTER": "characters",
    "ITEM": "items",
    "LOCATION": "locations",
    "LORE": "lore_articles",
}


def upgrade():
    # Ранее у статьи могло не быть расширения. Существующие данные не заменяем.
    for kind, table in TABLES.items():
        field = {"ITEM": "item_type", "LOCATION": "level"}.get(kind)
        extra = f", {field}" if field else ""
        missing = ", 'Не указано'" if field else ""
        op.execute(f"""
            INSERT INTO {table} (article_id{extra})
            SELECT a.id{missing} FROM articles a
            WHERE a.type = '{kind}'
              AND NOT EXISTS (SELECT 1 FROM characters WHERE article_id = a.id)
              AND NOT EXISTS (SELECT 1 FROM items WHERE article_id = a.id)
              AND NOT EXISTS (SELECT 1 FROM locations WHERE article_id = a.id)
              AND NOT EXISTS (SELECT 1 FROM lore_articles WHERE article_id = a.id)
        """)

    # Внешний ключ и PK уже запрещают дубли в одной таблице.
    # Проверяем также, что выбрана ровно одна из четырёх таблиц.
    op.execute("""
        CREATE FUNCTION check_article_extension() RETURNS trigger
        LANGUAGE plpgsql AS $$
        DECLARE
            key_id integer;
            expected text;
            found_types text[];
        BEGIN
            IF TG_TABLE_NAME = 'articles' THEN
                key_id := NEW.id;
            ELSIF TG_OP = 'DELETE' THEN
                key_id := OLD.article_id;
            ELSE
                IF TG_OP = 'UPDATE' AND NEW.article_id <> OLD.article_id THEN
                    RAISE EXCEPTION 'Cannot reassign article extension'
                        USING ERRCODE = '23514';
                END IF;
                key_id := NEW.article_id;
            END IF;

            SELECT type INTO expected FROM articles WHERE id = key_id;
            IF NOT FOUND THEN
                RETURN NULL;
            END IF;

            found_types := ARRAY(
                SELECT 'CHARACTER' FROM characters WHERE article_id = key_id
                UNION ALL SELECT 'ITEM' FROM items WHERE article_id = key_id
                UNION ALL SELECT 'LOCATION' FROM locations WHERE article_id = key_id
                UNION ALL SELECT 'LORE' FROM lore_articles WHERE article_id = key_id
            );
            IF found_types <> ARRAY[expected] THEN
                RAISE EXCEPTION 'Invalid extension for article % (type %)', key_id, expected
                    USING ERRCODE = '23514';
            END IF;
            RETURN NULL;
        END;
        $$
    """)
    # Статья и расширение создаются разными INSERT в одной транзакции.
    for table in ("articles", *TABLES.values()):
        events = "INSERT OR UPDATE OF type, id" if table == "articles" else "INSERT OR DELETE OR UPDATE OF article_id"
        op.execute(f"""
            CREATE CONSTRAINT TRIGGER article_extension_check
            AFTER {events} ON {table}
            DEFERRABLE INITIALLY DEFERRED
            FOR EACH ROW EXECUTE FUNCTION check_article_extension()
        """)


def downgrade():
    for table in ("articles", *TABLES.values()):
        op.execute(f"DROP TRIGGER article_extension_check ON {table}")
    op.execute("DROP FUNCTION check_article_extension()")
    # Заполненные расширения могли быть отредактированы. Сохраняем их.
