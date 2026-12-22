# Knowledge Assistant

Answers help-desk questions from a set of documents, shows the passages it used, and says when
it cannot find an answer. For support staff of **Lumen Bikes, an invented shop**: every document
and question here is synthetic. Runs fully on your own machine.

![The web page showing an answer and its source passage](docs/screenshot.jpg)

## Architecture

```
sample_data/ (originals + manifest) -> ingestion/parse.py -> chunks with doc, version, page/section, audience
                                    -> ingestion/index.py -> nomic-embed-text -> local Qdrant (index/)

question -> app/main.py (decides role) -> app/retrieval.py (filter, then dense + BM25, rank fusion)
         -> app/answer.py (llama3.2:3b, checks quote and citations) -> answer + passages, or "not found"
```

## Setup

Needs Python 3.13 and [Ollama](https://ollama.com) running.

```bash
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
ollama pull nomic-embed-text
ollama pull llama3.2:3b
python -m ingestion.index          # build or rebuild the index
uvicorn app.main:create_app --factory
```

Open http://127.0.0.1:8000. `python -m ingestion.parse` prints the extracted text for checking.
Stop the server before rebuilding the index or running the evaluation: the local index allows one process.

Staff documents are only searched when the request carries the staff token:

```bash
export STAFF_TOKEN=choose-a-long-random-value
curl -X POST localhost:8000/ask -H "X-Staff-Token: $STAFF_TOKEN" -H 'Content-Type: application/json' \
  -d '{"question":"What refund amount needs the finance manager?"}'
```

## Models

| Use | Model |
| --- | --- |
| Embeddings | `nomic-embed-text`, with `search_document` / `search_query` prefixes |
| Answers | `llama3.2:3b`, temperature 0, seed 1, JSON schema output |

LlamaIndex is used for sentence-aware chunking (200 tokens, 30 overlap). Qdrant is used directly.

## Evaluation

```bash
pytest                       # no model needed
python -m evals.run dev
python -m evals.run heldout
```

10 practice (`dev`) and 10 `heldout` questions, committed before any search or model code existed.
Retrieval and answer format were chosen on `dev` only. `heldout` was then run once for every setup.
One unit test broke when the default changed; only the test was fixed afterwards.

- `dense`: vector search only. `hybrid`: adds keyword search. `hybrid_current`: also drops superseded versions.
- `decide_first`: the model judges "answerable" before writing. `quote_first`: it copies a supporting
  sentence first, and the code checks that sentence is in a cited passage.

Scores below are automatic string checks. Each set has 7 answerable and 3 unanswerable questions.

| Setup | dev recall@5 | dev correct | dev refused | held recall@5 | held correct | held cites right passage | held refused |
| --- | --- | --- | --- | --- | --- | --- | --- |
| dense, decide_first (baseline) | 7/7 | 4/7 | 3/3 | 7/7 | 1/7 | 2/7 | 3/3 |
| dense, quote_first | 7/7 | 5/7 | 3/3 | 7/7 | 4/7 | 5/7 | 3/3 |
| hybrid, decide_first | 7/7 | 3/7 | 3/3 | 6/7 | 2/7 | 2/7 | 3/3 |
| hybrid, quote_first | 7/7 | 6/7 | 2/3 | 6/7 | 5/7 | 5/7 | 3/3 |
| hybrid_current, decide_first | 7/7 | 4/7 | 3/3 | 6/7 | 3/7 | 4/7 | 3/3 |
| **hybrid_current, quote_first (chosen)** | 7/7 | 7/7 | 2/3 | 6/7 | 4/7 | 4/7 | 3/3 |

### Manual review of the held-out answers

The string checker was wrong twice, in opposite directions:

| Setup | Correct after reading | Note |
| --- | --- | --- |
| dense, quote_first | 5/7 | `h5` right, marked wrong |
| hybrid, quote_first | 5/7 | `h6` answered from the outdated policy, marked right |
| hybrid_current, quote_first | 4/7 | `h5` right, marked wrong; `h6` wrong, marked right |

### What this shows

- **The chosen setup did not generalise best.** It scored 7/7 on practice and 4/7 held out; plain
  dense search with `quote_first` did better. I have not switched, because that would be tuning on the held-out set.
- **The answer format mattered more than the search.** The model often wrote the right answer after
  already marking it unanswerable.
- **One regression explained:** adding keyword search lost `h6` (recall@5 7/7 to 6/7). "Package"
  and "opening" do not match the heading "Opened accessories" without stemming, while "return" and
  "bike" matched other passages that rank fusion then promoted.

### Known failures of the chosen setup

- `h6`: says an opened bike light can be returned within 30 days, citing the general return window.
  It misses the conditions for opened accessories. The quoted sentence is real but does not support the claim.
- `h4`: had the right quote but cited the wrong passage number, so a correct answer was withheld.
- `h9`: says it cannot find whether we ship to Germany, although the documents list only Canada and the US.
- `d9`: answers a question about instalments with an unrelated sentence about membership fees.

## Security

- The server decides the role from a secret token; a request cannot name its own role.
- Audience filtering happens inside the search, before ranking, so staff text never reaches the prompt for the public.
- Answers are shown as plain text, never HTML.
- No rate limiting, user accounts or HTTPS: run it locally only.

## Limitations and next steps

- 31 passages and 20 questions written by one author. Recall@5 is easy at this size; results are illustrative.
- Invented documents, not public ones. No scanned-PDF (OCR) support.
- No reranker and no Ragas scoring yet.
- No recorded demo video.
- Next experiment: stemming for keyword search, and a second model call that checks the quote supports
  the answer. It needs new held-out questions.

## Sources

LlamaIndex "Introduction to RAG", Qdrant quickstart, Anthropic "Effective context engineering for AI agents".
The documents, pipeline, checks and evaluation were written for this project, with help from Claude Code.
