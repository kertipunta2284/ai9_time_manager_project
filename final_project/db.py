import aiosqlite

DB_FILE = "bot_data.db"

async def init_db():
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                schedule TEXT
            );
        """)
        await db.commit()

async def execute_query(query: str, params: tuple = ()):
    async with aiosqlite.connect(DB_FILE) as db:
        async with db.execute(query, params) as cursor:
            await db.commit()
            return cursor.rowcount

async def fetch_query(query: str, params: tuple = ()):
    async with aiosqlite.connect(DB_FILE) as db:
        async with db.execute(query, params) as cursor:
            return await cursor.fetchall()

