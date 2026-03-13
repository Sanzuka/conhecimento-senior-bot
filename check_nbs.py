import asyncio
import json
from notebooklm import NotebookLMClient

async def main():
    async with await NotebookLMClient.from_storage() as client:
        nbs = await client.notebooks.list()
        # sort by creation date descending
        nbs.sort(key=lambda nb: nb.created_at, reverse=True)
        print("YOUR LATEST NOTEBOOKS:")
        for nb in nbs[:3]:
            # print out with creation date
            print(f"Title: {nb.title}")
            print(f"ID: {nb.id}")
            print(f"Created at: {nb.created_at}")
            print("-" * 20)

if __name__ == "__main__":
    asyncio.run(main())
