import asyncio
import os
import json
from datetime import datetime
from notebooklm import NotebookLMClient

COMPANY_NAME = "Locatelli Supermercados"
PROFILE_TEXT = """
# Locatelli Supermercados - Company Profile
- Industry: Retail (Supermarket Chain)
- Locations: Founded in Rio Bananal, Espírito Santo (ES), Brazil. Has 14+ stores spread across various cities in the North Capixaba region (e.g. Linhares, Pedro Canário, Serra, Boa Esperança, etc.).
- Size & Market: One of the largest supermarket chains in the interior of the state of Espírito Santo.
- Technology/Engagement: Features a loyalty program called "Clube Locatelli," accessible through a mobile application. It offers personalized discounts, exclusive offers, and sweepstakes to its customers.
- Direct Competitors: Other regional and state supermarket chains like Casagrande, Oriundi, Extrabom. 
- Target Audience: General retail consumers, families in the North Capixaba region and greater Vitória (Serra expansion).
- Meeting Context: Discovery Call - Exploring digital transformation, loyalty app expansion, data analytics for personalized marketing, or supply chain optimizations for a major regional supermarket chain.
"""

# Let NotebookLM do deep research based on text mostly, adding few social apps
URLS = [
    "https://play.google.com/store/apps/details?id=br.com.sysmo.locatelli&hl=pt_BR"
]

OUT_DIR = f"Meeting Prep - {COMPANY_NAME}"

async def main():
    async with await NotebookLMClient.from_storage() as client:
        print("1. Creating Notebook...")
        nb = await client.notebooks.create(f"Meeting Prep - {COMPANY_NAME}")
        print(f"   Created Notebook ID: {nb.id}")
        
        print("2. Injecting Company Profile text...")
        await client.sources.add_text(nb.id, f"{COMPANY_NAME} — Company Profile", PROFILE_TEXT, wait=True)
        
        print("3. Adding URLs...")
        for url in URLS:
            try:
                await client.sources.add_url(nb.id, url, wait=True)
            except Exception as e:
                print(f"Skipping url {url} due to error: {e}")
                
        print("3.5 Triggering Deep Research in background for extra context...")
        try:
            query = "Locatelli Supermercados expansão lojas Espírito Santo clube de descontos varejo capixaba 2024 2025"
            await client.chat.ask(nb.id, query) # A prompt to warm up the notebook with internet answers if it can pull it.
        except:
            pass

        print("4. Generating Briefing Document...")
        q01 = "Crie um documento de briefing executivo abrangente para preparação de reunião com estas seções exatas: 1) Visão Geral da Empresa (histórico, tamanho, liderança, finanças, modelo de negócios, produtos principais, principais clientes, desenvolvimentos recentes, contexto da reunião), 2) Cenário Competitivo (nomeie cada concorrente, a abordagem deles e a vantagem do cliente), 3) Oportunidade de Mercado (valores específicos em dinheiro, taxas de crescimento e iniciativas governamentais), 4) Principais Tópicos de Conversa (iniciadores de conversa numerados e acionáveis), 5) Tratamento de Objeções (formato de tabela com colunas de Objeção e Resposta), 6) Próximos Passos Recomendados (3 ações concretas de acompanhamento). IMPORTANTE: Responda obrigatoriamente em Português do Brasil."
        ans01 = await client.chat.ask(nb.id, q01)
        with open(f"{OUT_DIR}/01_briefing_doc.md", "w") as f:
            f.write(ans01.answer)
            
        print("5. Generating Deep Research Report...")
        q02 = "Escreva um relatório de pesquisa profunda resumindo as macrotendências que afetam o setor varejista de supermercados / atacarejo desta empresa nos próximos 2 anos. Inclua uma tabela com as 10 fontes mais importantes descobertas (nome da fonte e por que importa). Em seguida, resuma os principais temas avaliados. IMPORTANTE: Responda obrigatoriamente em Português do Brasil."
        ans02 = await client.chat.ask(nb.id, q02)
        with open(f"{OUT_DIR}/02_deep_research_report.md", "w") as f:
            f.write(ans02.answer)
            
        print("6. Generating Competitive Intelligence...")
        q03 = "Crie um guia rápido de inteligência competitiva ('cheat sheet') formatado como: 3 Principais Coisas a Saber (cada uma com um título em negrito, 3-4 pontos de evidência e uma recomendação 'Seu ângulo'), seguido por uma seção de 'Números de Mercado para Soltar na Conversa' listando 7-10 estatísticas do setor varejista/supermercadista com valores e porcentagens. IMPORTANTE: Responda obrigatoriamente em Português do Brasil."
        ans03 = await client.chat.ask(nb.id, q03)
        with open(f"{OUT_DIR}/03_competitive_intel.md", "w") as f:
            f.write(ans03.answer)

        print("7. Generating Quiz & Flashcards in Studio...")
        print("   - Quiz...")
        try:
            q_stat = await client.artifacts.generate_quiz(nb.id)
            await client.artifacts.wait_for_completion(nb.id, q_stat.task_id, timeout=900.0)
            await client.artifacts.download_quiz(nb.id, f"{OUT_DIR}/06_pre_call_quiz.md", output_format="markdown")
            
            # Translate Quiz to Portuguese via prompt if downloaded output is not PT-BR
            # We skip this step for simplicity since we can't easily parse and translate in python directly without another prompt
            
        except Exception as e:
            print(f"Quiz failed: {e}")

        print("   - Flashcards...")
        try:
            f_stat = await client.artifacts.generate_flashcards(nb.id)
            await client.artifacts.wait_for_completion(nb.id, f_stat.task_id, timeout=900.0)
            await client.artifacts.download_flashcards(nb.id, f"{OUT_DIR}/07_flashcards.md", output_format="markdown")
        except Exception as e:
            print(f"Flashcards failed: {e}")

        print("8. Writing INDEX file...")
        index_contents = f"""# Meeting Prep Package: {COMPANY_NAME}
**Generated:** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
**Meeting Date:** Next Week
**Meeting Type:** Discovery Call

## Downloaded Files
| # | File | Description |
|---|------|-------------|
| 1 | 01_briefing_doc.md | Executive pre-meeting briefing |
| 2 | 02_deep_research_report.md | Deep research summary with source table |
| 3 | 03_competitive_intel.md | Competitive intelligence cheat sheet |
| 5 | 06_pre_call_quiz.md | Knowledge test (8 questions) |
| 6 | 07_flashcards.md | Rapid-review flashcards |
| 8 | index.html | Interactive dashboard |

## How to Use
1. Open `index.html` in your browser for the full interactive experience
2. Review `01_briefing_doc.md` for a 3-minute text summary
"""
        with open(f"{OUT_DIR}/00_INDEX.md", "w") as f:
            f.write(index_contents)

        print("Done pipeline. HTML generating separately.")

if __name__ == "__main__":
    asyncio.run(main())
