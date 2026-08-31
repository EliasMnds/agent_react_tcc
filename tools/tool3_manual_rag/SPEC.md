# Tool 3 — `consult_manual`

| Campo | Valor |
|-------|-------|
| Função exposta ao modelo | `consult_manual` |
| Pasta | `tools/tool3_manual_rag/` |
| Chama LLM na execução? | **Sim** — único das nove. Depois do retrieval no Chroma, gera resposta com `deepseek-chat` |
| Quem decide chamar | O reasoner, quando precisa de **procedimento / contexto** que a planta sozinha não dá |

Documento para quem **não** abre o código. Corpus e ingest: [`data/README.md`](../../data/README.md), [`docs/ARCHITECTURE.md`](../../docs/ARCHITECTURE.md) § RAG.

---

## Em uma frase

É a **consulta ao manual técnico** (Instrução de Trabalho e, se ingestidos, RT/FP/PDS): o agente pergunta em linguagem natural e recebe um trecho fundamentado + **citação** (`IT_CA01.json · A.2`).

---

## Onde entra no fluxo

```
monitor_process / sensors   →  fatos da planta (o que está acontecendo)
consult_manual              →  o que o documento manda fazer    ← AQUI (opcional)
notify_user / ask_user      →  fala com o operador, repetindo a citation
```

**Não** substitui a tool 1. O roteiro *em tempo real* (passo atual, atrasado ou não) vem de `monitor_process`. Esta tool é contexto narrativo: “o que o A.2 pede?”, “qual o limiar do mancal no IT?”.

No pack banca de 5 minutos ela é **opcional**. Alerta CA02 + FP funcionam **sem** índice RAG. Só use na demo se `python scripts/ingest.py --docs data/processo_ouro --reset` já rodou.

---

## Por que importa / o que muda no fluxo

Sem ela, o agente só descreve sensores e passos que o motor já serializou. Com ela, a fala final pode **ancorar** uma ação no documento oficial — requisito acadêmico (rastreio, não alucinar procedimento).

A observation traz `citation`. O prompt manda **repetir** essa string na fala ao operador. Isso é o que diferencia “consultei o IT” de um parágrafo inventado.

Se o índice Chroma **não existir**, a tool devolve `source="error"` e a mensagem “Índice RAG indisponível…”. **Não inventa** passo. O furo é o reasoner *ignorar* essa observation e falar como se tivesse lido o PDF.

---

## Entrada

### A) Argumentos do modelo

| Campo | Obrigatório? | Significado |
|-------|--------------|-------------|
| `process_id` | Sim | Ex.: `"CA01"` — vira prefixo `[CA01]` na pergunta (ajuda o filtro de corpus). |
| `query` | Sim | Pergunta em português, ex.: `"o que o passo A.2 exige no DDS?"` |

### B) Origem dos dados

| Fonte | Caminho | Papel |
|-------|---------|-------|
| **Corpus versionado** | `data/processo_ouro/CAxx/IT_CAxx.json` | Flatten: **um chunk de texto por passo** |
| **Índice** | `chroma_db/` (local, fora do Git) | Retrieval por similaridade |
| **Embeddings** | Modelo local `BAAI/bge-m3` | Sem chamada DeepSeek |
| **Geração** | `deepseek-chat` + template `rag/query.py` | **Segundo** LLM, distinto do reasoner |

Os ITs de **simulação** (`CENARIOS_0_10/`) e os ITs de **RAG** (`data/processo_ouro/`) são árvores diferentes. O ingest **não** alimenta o motor da planta.

PDFs RT/FP/PDS só entram se estiverem na pasta e tiverem sido ingestidos. A demo de banca **não** depende deles.

Há ainda um fallback de escopo (`SCOPE_LLM_FALLBACK`): se a query não trouxer código CA, pode haver **+1** chamada `deepseek-chat` só para escolher o procedimento. Com `[CA01]` no texto, isso em geral não dispara.

---

## Como funciona

1. Monta a pergunta `"[CA02] temperatura do mancal no IT"`.
2. Retrieval no Chroma (chunks do flatten).
3. `deepseek-chat` redige a resposta só com os trechos (template QA).
4. Devolve `answer`, `citation` do melhor chunk, `source_chunks` curtos (texto truncado).

Custo: **+1** (ou +2) ida à API **além** dos steps do reasoner.

---

## O que devolve

| Campo | Significado |
|-------|-------------|
| `answer` | Texto gerado (ou mensagem de erro honesta) |
| `source` | `"rag"` se o índice existia; `"error"` se não |
| `citation` | Ex.: `IT_CA01.json · A.2` — repetir na fala |
| `source_chunks` | Trechos + score + `step_id` |

---

## Exemplo — operador pergunta o passo A.2 do CA01

Chat (não é `/sim`): *“O que o passo A.2 do CA01 pede?”*

O reasoner (depois ou em vez de só olhar o monitor) chama:

```json
{
  "name": "consult_manual",
  "arguments": {
    "process_id": "CA01",
    "query": "o que o passo A.2 exige"
  }
}
```

Observation (forma):

```json
{
  "process_id": "CA01",
  "query": "o que o passo A.2 exige",
  "source": "rag",
  "citation": "IT_CA01.json · A.2",
  "answer": "No A.2 o operador confirma …"
}
```

A fala ao operador **deve** conter `IT_CA01.json · A.2`. Sem ingest, `source` é `error` e a banca não deve fingir que leu o PDF.

---

## O que esta tool não faz

- Não avança a planta.
- Não substitui `expected_sensors` / leituras ao vivo.
- O reasoner **não vê** o template interno do RAG — só a observation.

---

## Limitações úteis na banca

- Sem ingest = erro honesto; o texto final ainda pode alucinar se o modelo ignorar `source=error`.
- G3 de eval publicado é **replay**, não prova que o DeepSeek “passou no RAG” ao vivo.
- Segunda conta de tokens (`deepseek-chat`), independente do reasoner.
