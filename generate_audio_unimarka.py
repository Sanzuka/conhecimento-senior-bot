import asyncio
import os
from notebooklm import NotebookLMClient

notebook_id = "87258abe-9eef-4293-a40a-94baa4feb5ba"
out_dir = "Meeting Prep - UNIMARKA"

async def main():
    async with await NotebookLMClient.from_storage() as client:
        print("Generating Audio Briefing...")
        try:
            # We request audio_format='brief' and audio_length='short' to be fast
            a_stat = await client.artifacts.generate_audio(notebook_id, audio_format="brief", audio_length="short", wait=False)
            await client.artifacts.wait_for_completion(notebook_id, a_stat.task_id)
            await client.artifacts.download_audio(notebook_id, f"{out_dir}/audio_briefing.mp3")
            print("Audio downloaded successfully!")
        except Exception as e:
            print(f"Audio failed: {e}")

if __name__ == "__main__":
    asyncio.run(main())
