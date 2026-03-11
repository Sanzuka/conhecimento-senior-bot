import asyncio
from fastmcp import FastMCP
from notebooklm import NotebookLMClient

mcp = FastMCP("NotebookLM")

@mcp.tool()
async def list_notebooks() -> str:
    """List all your NotebookLM notebooks."""
    async with await NotebookLMClient.from_storage() as client:
        notebooks = await client.notebooks.list()
        if not notebooks:
            return "No notebooks found."
        return "\n".join([f"- {nb.title} (ID: {nb.id})" for nb in notebooks])

@mcp.tool()
async def notebook_create(title: str) -> str:
    """Create a new NotebookLM notebook by title."""
    async with await NotebookLMClient.from_storage() as client:
        nb = await client.notebooks.create(title)
        return f"Created notebook '{nb.title}' with ID: {nb.id}"

@mcp.tool()
async def notebook_query(notebook_id: str, query: str) -> str:
    """Ask a question to a specific NotebookLM notebook. Provide the notebook ID (or a unique prefix)."""
    async with await NotebookLMClient.from_storage() as client:
        result = await client.chat.ask(notebook_id, query)
        return result.answer

@mcp.tool()
async def source_add_url(notebook_id: str, url: str) -> str:
    """Add a web URL as a source to the specified notebook."""
    async with await NotebookLMClient.from_storage() as client:
        await client.sources.add_url(notebook_id, url, wait=True)
        return f"Successfully added {url} to notebook."

@mcp.tool()
async def source_add_text(notebook_id: str, title: str, text: str) -> str:
    """Add raw text as a document source to the notebook."""
    async with await NotebookLMClient.from_storage() as client:
        await client.sources.add_text(notebook_id, title, text, wait=True)
        return f"Successfully added text document '{title}' to notebook."

@mcp.tool()
async def studio_create_audio(notebook_id: str, output_path: str) -> str:
    """Generate and immediately download an Audio Briefing (Podcast) from the notebook to an output path. This takes ~3-5 mins."""
    async with await NotebookLMClient.from_storage() as client:
        stat = await client.artifacts.generate_audio(notebook_id)
        await client.artifacts.wait_for_completion(notebook_id, stat.task_id)
        path = await client.artifacts.download_audio(notebook_id, output_path)
        return f"Successfully downloaded audio to {path}."

@mcp.tool()
async def studio_create_quiz(notebook_id: str, output_path: str) -> str:
    """Generate and immediately download a 10-question Quiz from the notebook. Saves output as markdown."""
    async with await NotebookLMClient.from_storage() as client:
        stat = await client.artifacts.generate_quiz(notebook_id)
        await client.artifacts.wait_for_completion(notebook_id, stat.task_id)
        path = await client.artifacts.download_quiz(notebook_id, output_path, output_format="markdown")
        return f"Successfully downloaded quiz to {path}."

@mcp.tool()
async def studio_create_flashcards(notebook_id: str, output_path: str) -> str:
    """Generate and immediately download Flashcards from the notebook. Saves output as markdown."""
    async with await NotebookLMClient.from_storage() as client:
        stat = await client.artifacts.generate_flashcards(notebook_id)
        await client.artifacts.wait_for_completion(notebook_id, stat.task_id)
        path = await client.artifacts.download_flashcards(notebook_id, output_path, output_format="markdown")
        return f"Successfully downloaded flashcards to {path}."

@mcp.tool()
async def studio_create_infographic(notebook_id: str, output_path: str) -> str:
    """Generate and immediately download a market infographic from the notebook. Saves output as an image (.png)."""
    async with await NotebookLMClient.from_storage() as client:
        stat = await client.artifacts.generate_infographic(notebook_id)
        await client.artifacts.wait_for_completion(notebook_id, stat.task_id)
        path = await client.artifacts.download_infographic(notebook_id, output_path)
        return f"Successfully downloaded infographic to {path}."

if __name__ == "__main__":
    mcp.run()
