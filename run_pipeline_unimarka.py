import asyncio
import os
import json
from datetime import datetime
from notebooklm import NotebookLMClient

COMPANY_NAME = "UNIMARKA"
PROFILE_TEXT = """
# UNIMARKA - Company Profile
- Founded: 1994, HQ: Colatina, Espírito Santo, Brazil
- CEO: Edson Varnier
- Revenue: ~R$ 1.9 billion to R$ 2 billion (as of Nov 2023)
- Operations: Wholesale & distributor, present in ES, MG, RJ, BA, SE, SP. Serves small and medium retailers (supermarkets, grocery stores, pharmacies, etc.). Over 22,000 clients.
- Tech Stack/Partners: SAP S/4 Hana, Fusion DMS system (for intelligent routing to enhance agility and reduce costs).
- Competitors: Atacadão S/A, Martins Atacado, Tenda Atacado, Assai, Makro, Profarma, Gazin, etc.
- News: Recognized as the largest wholesaler in ES by ABAD/NielsenIQ in 2022 and 2023. Fast-growing, top 10 largest wholesalers in Brazil.
- Meeting Context: Potential partnership/sales pitch regarding AI and digital transformation solutions to further optimize their logistics, sales forecasting, and operations.
"""

URLS = [
    "https://unimarka.com.br",
    "https://www.atacadounimarka.com.br"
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
                
        print("4. Generating Briefing Document...")
        q01 = "Crie um documento de briefing executivo abrangente para preparação de reunião com estas seções exatas: 1) Visão Geral da Empresa (histórico, tamanho, liderança, finanças, modelo de negócios, produtos principais, principais clientes, desenvolvimentos recentes, contexto da reunião), 2) Cenário Competitivo (nomeie cada concorrente, a abordagem deles e a vantagem do cliente), 3) Oportunidade de Mercado (valores específicos em dinheiro, taxas de crescimento e iniciativas governamentais), 4) Principais Tópicos de Conversa (iniciadores de conversa numerados e acionáveis), 5) Tratamento de Objeções (formato de tabela com colunas de Objeção e Resposta), 6) Próximos Passos Recomendados (3 ações concretas de acompanhamento). IMPORTANTE: Responda obrigatoriamente em Português do Brasil."
        ans01 = await client.chat.ask(nb.id, q01)
        with open(f"{OUT_DIR}/01_briefing_doc.md", "w") as f:
            f.write(ans01.answer)
            
        print("5. Generating Deep Research Report...")
        q02 = "Escreva um relatório de pesquisa profunda resumindo as macrotendências que afetam o setor desta empresa nos próximos 2 anos. Inclua uma tabela com as 10 fontes mais importantes descobertas, com colunas para o Nome da Fonte e Por Que Isso Importa. Em seguida, resuma os principais temas avaliados. IMPORTANTE: Responda obrigatoriamente em Português do Brasil."
        ans02 = await client.chat.ask(nb.id, q02)
        with open(f"{OUT_DIR}/02_deep_research_report.md", "w") as f:
            f.write(ans02.answer)
            
        print("6. Generating Competitive Intelligence...")
        q03 = "Crie um guia rápido de inteligência competitiva ('cheat sheet') formatado como: 3 Principais Coisas a Saber (cada uma com um título em negrito, 3-4 pontos de evidência e uma recomendação 'Seu ângulo'), seguido por uma seção de 'Números de Mercado para Soltar na Conversa' listando 7-10 estatísticas específicas com valores e porcentagens. IMPORTANTE: Responda obrigatoriamente em Português do Brasil."
        ans03 = await client.chat.ask(nb.id, q03)
        with open(f"{OUT_DIR}/03_competitive_intel.md", "w") as f:
            f.write(ans03.answer)

        # Generate Quiz & Flashcards
        print("7. Generating Quiz & Flashcards in Studio...")
        # Note: artifacts.generate_* methods return Status object, wait_for_completion, then download.
        print("   - Quiz...")
        try:
            q_stat = await client.artifacts.generate_quiz(nb.id) # difficulty medium
            await client.artifacts.wait_for_completion(nb.id, q_stat.task_id, timeout=900.0)
            await client.artifacts.download_quiz(nb.id, f"{OUT_DIR}/06_pre_call_quiz.md", output_format="markdown")
        except Exception as e:
            print(f"Quiz failed: {e}")

        print("   - Flashcards...")
        try:
            f_stat = await client.artifacts.generate_flashcards(nb.id)
            await client.artifacts.wait_for_completion(nb.id, f_stat.task_id, timeout=900.0)
            await client.artifacts.download_flashcards(nb.id, f"{OUT_DIR}/07_flashcards.md", output_format="markdown")
        except Exception as e:
            print(f"Flashcards failed: {e}")

        # Generating Index File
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

## Cloud Resources
- **NotebookLM Notebook:** https://notebooklm.google.com/notebook/{nb.id}

## How to Use
1. Open `index.html` in your browser for the full interactive experience
2. Review `01_briefing_doc.md` for a 3-minute text summary
"""
        with open(f"{OUT_DIR}/00_INDEX.md", "w") as f:
            f.write(index_contents)

        print("Done pipeline. HTML generating separately.")

if __name__ == "__main__":
    asyncio.run(main())
