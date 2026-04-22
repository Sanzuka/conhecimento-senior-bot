import asyncio

from notebooklm import NotebookLMClient


async def test():
    try:
        print("Checking client...")
        async with await NotebookLMClient.from_storage() as client:
            print("Listing notebooks...")
            nbs = await client.notebooks.list()
            print(f"Found {len(nbs)} notebooks")
            print("Creating test notebook...")
            # nb = await client.notebooks.create("Test Antigravity")
            # print(f"Created: {nb.title} ({nb.id})")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(test())
