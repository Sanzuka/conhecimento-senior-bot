# Auditoria técnica do projeto (`conhecimento-senior-bot`)

Data da auditoria: **2026-04-22 (UTC)**.

## Escopo e método

Esta auditoria focou em:

1. saúde de código (lint e consistência);
2. executabilidade local do projeto para testes;
3. pontos de segurança operacional nos módulos MCP auxiliares.

Comandos usados:

- `ruff check .`
- `PYTHONPATH=src pytest -q tests/unit`

## Achados principais e soluções aplicáveis

### 1) Dívida de qualidade/lint elevada (64 ocorrências)

**Evidência:** o `ruff` reportou **64 erros**, com destaque para:

- imports não ordenados e imports não usados;
- múltiplos espaços em branco/trailing whitespace;
- `bare except` (captura genérica sem tipo);
- problemas de boas práticas em exceções (`raise ... from err`).

**Risco:** dificulta manutenção, revisão e aumenta chance de regressão silenciosa.

**Soluções aplicáveis (prioridade alta):**

1. Rodar correção automática inicial:
   - `ruff check . --fix`
2. Criar gate em CI (falhar PR quando `ruff check .` falhar).
3. Tratar manualmente os achados não auto-fixáveis (`B904`, `E722` etc.).
4. Separar scripts experimentais fora do escopo de CI (ou aplicar padrão mínimo também neles).

---

### 2) Testes unitários não executam em ambiente "limpo" sem bootstrap de dependências

**Evidência:** execução de `pytest` falhou por dependência ausente (`httpx`) após resolver `PYTHONPATH`.

**Risco:** onboarding lento, falsos negativos em CI/local e baixa confiabilidade de validação rápida.

**Soluções aplicáveis (prioridade alta):**

1. Documentar comando único de bootstrap no README (ex.: `uv sync --extra dev` ou equivalente).
2. Incluir verificação pré-teste no CI para garantir ambiente de dependências.
3. Opcional: adicionar `Makefile`/script `make test-unit` com setup explícito.

---

### 3) Persistência de token OAuth do Calendar sem hardening explícito de permissões

**Evidência:** arquivo de token era salvo sem ajuste explícito para permissão restrita.

**Risco:** em ambientes com `umask` permissiva, credenciais podem ficar legíveis por outros usuários do host.

**Solução aplicada nesta auditoria (já implementada):**

- após gravar o token, o código agora aplica permissão `0600` (`rw-------`) com `os.chmod`.

**Impacto:** reduz exposição acidental de credenciais locais.

---

## Recomendações de plano (7 dias)

1. **Dia 1-2:** zerar `ruff` nos diretórios críticos (`src/notebooklm`, `src/mcp_server_*`).
2. **Dia 3-4:** estabilizar execução de testes unitários com setup reproduzível.
3. **Dia 5:** incluir checks em CI (`ruff`, `pytest unit`).
4. **Dia 6-7:** revisar scripts operacionais (pipelines locais) e mover os não suportados para `examples/`.

## Critério de pronto sugerido

- `ruff check .` sem erros;
- `pytest -q tests/unit` executando em ambiente provisionado por comando único;
- segredos locais com permissão restrita e política documentada.

## Status de implementação (2026-04-22)

- ✅ Lint global ajustado para estado verde (`ruff check .`).
- ✅ Hardening de token OAuth Calendar aplicado (`0600`).
- ✅ Bootstrap de desenvolvimento padronizado com `uv sync --extra dev` e alvos `make`.
