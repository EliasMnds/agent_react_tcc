# Corpus RAG — Processo Ouro

O índice vetorial (`chroma_db/`) **não** entra no Git. O corpus versionado são os 10 ITs JSON:

```
data/processo_ouro/CAxx/IT_CAxx.json
```

Hashes em `data/CORPUS_MANIFEST.json`. O RAG MVP indexa os **IT JSON** (um chunk por passo). PDFs de RT/FP/PDS e IT, se existirem na pasta, entram como enrichment (splitter) e o manifesto registra `status: presente` com SHA256; se faltarem, `ausente`. Não é necessário um zip extra.

## Conferir o manifesto

```bash
python scripts/corpus_manifest.py --check
```

## Reindexar

```bash
python scripts/ingest.py --docs data/processo_ouro --reset
```

A ingestão cria um chunk por passo IT (não parte o JSON no splitter semântico). PDF/DOCX, se existirem, seguem o caminho antigo (splitter).

## Eval de retrieval (sem LLM)

Depois do ingest:

```bash
python scripts/eval_rag.py
```

Relatório em `output/evaluation/rag_report.json` (gitignorado). Alvo documentado: **hit@3 ≥ 70%**.

Os roteiros da simulação continuam em `CENARIOS_0_10/`. O RAG lê só `data/processo_ouro/`.
