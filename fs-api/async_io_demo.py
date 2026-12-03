import asyncio

import aiosqlite


async def database_task(task_name):
    async with aiosqlite.connect(":memory:") as db:
        await db.execute(
            "CREATE TABLE demo (id INTEGER PRIMARY KEY, message TEXT)"
        )
        await db.execute(
            "INSERT INTO demo (message) VALUES (?)",
            (f"Hello from {task_name}",)
        )
        await db.commit()

        async with db.execute("SELECT message FROM demo") as cursor:
            result = await cursor.fetchone()

        print(f"{task_name}: {result[0]}")


async def main():
    print("Running async database operations...")
    await asyncio.gather(
        database_task("Task A"),
        database_task("Task B")
    )
    print("Async operations completed successfully.")


if __name__ == "__main__":
    asyncio.run(main())
