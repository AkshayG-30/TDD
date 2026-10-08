import os
import asyncio
from groq import AsyncGroq
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("GROQ_API_KEY")

async def main():
    client = AsyncGroq(api_key=api_key)
    models = await client.models.list()
    for m in models.data:
        print(m.id)

asyncio.run(main())
