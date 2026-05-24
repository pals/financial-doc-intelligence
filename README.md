# Financial Document Intelligence

A production-ready RAG (Retrieval-Augmented Generation) API that ingests financial PDFs and answers questions, extracts structured data, and generates executive summaries — powered by Groq (Llama 3.1) and backed by AWS.

## Table of Contents

- [Architecture](#architecture)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Local Development](#local-development)
- [Streamlit UI](#streamlit-ui)
- [API Reference](#api-reference)
- [AWS Deployment](#aws-deployment)
- [LLMOps & Monitoring](#llmops--monitoring)
- [Sample Output](#sample-output)

---

## Architecture

```mermaid
flowchart TD
    Client([Client])

    subgraph API["FastAPI — app/"]
        Ingest[POST /ingest]
        Status[GET /status/:job_id]
        Extract[POST /extract]
        Query[POST /query]
        Summarize[POST /summarize]
    end

    subgraph Ingestion["Background ingestion"]
        Parser[PyMuPDF parser\npage text + tables]
        Chunker[Recursive chunker\n1 000 tokens / 200 overlap]
        Embedder[SentenceTransformer\nall-MiniLM-L6-v2]
        FAISS[(FAISS\nin-process index)]
    end

    subgraph RAG["RAG chain — LangChain + Groq"]
        Retriever[Top-5 similarity search]
        LLM[Llama 3.1 8B\nvia Groq API]
    end

    subgraph AWS["AWS"]
        S3[(S3\nPDF storage +\nFAISS snapshots)]
        DynamoDB[(DynamoDB\njob tracking)]
        CW[CloudWatch\nmetrics + logs]
    end

    subgraph LLMOps["LLMOps — llmops/"]
        CostTracker[Cost tracker]
        CWLogger[CloudWatchMetricsLogger]
        RAGAS[RAGAS evaluation\nfaithfulness · relevancy · recall]
    end

    Client -->|PDF upload| Ingest
    Ingest -->|create job| DynamoDB
    Ingest -->|async| Parser --> Chunker --> Embedder --> FAISS
    Chunker -->|raw PDF| S3
    FAISS -->|snapshot| S3
    Embedder -->|job done| DynamoDB

    Client -->|poll| Status --> DynamoDB

    Client -->|doc_id| Extract & Query & Summarize
    Extract & Query & Summarize --> Retriever --> FAISS
    Retriever --> LLM --> Client

    LLM -->|tokens + latency| CostTracker --> CWLogger --> CW
```

**Key design choices:**

| Concern | Choice | Reason |
|---|---|---|
| LLM | Groq Llama 3.1 8B | Free tier, ~500 tok/s, zero cold start |
| Embeddings | all-MiniLM-L6-v2 | Runs locally, free, 384-dim |
| Vector store | FAISS (in-process) | No infra; index snapshotted to S3 |
| Job state | DynamoDB | Serverless, single-table, cheap |
| PDF parsing | PyMuPDF | Fast, accurate table extraction |

---

## Prerequisites

| Tool | Min version | Notes |
|---|---|---|
| Python | 3.11 | 3.12 also works |
| Docker + Compose | 24 / 2.24 | For local dev |
| Groq API key | — | Free at [console.groq.com](https://console.groq.com) |
| AWS account | — | Production only; LocalStack used locally |

---

## Installation

```bash
git clone https://github.com/your-org/financial-doc-intelligence
cd financial-doc-intelligence

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

Copy and fill in the environment file:

```bash
cp .env.example .env
```

```dotenv
# .env
GROQ_API_KEY=gsk_...
AWS_REGION=us-east-1
S3_BUCKET_NAME=financial-doc-intelligence
DYNAMODB_TABLE=financial-doc-jobs
API_KEY=your-secret-api-key
LOG_LEVEL=INFO
FAISS_INDEX_PATH=./data/faiss_index
```

---

## Local Development

The local stack replaces AWS with **LocalStack** (S3 + DynamoDB emulation). No AWS account or charges needed.

### Start services

```bash
docker compose -f infrastructure/docker/docker-compose.yml up --build
```

This starts:
- **FastAPI** on `http://localhost:8000` with hot-reload
- **LocalStack** on `http://localhost:4566` (auto-creates the S3 bucket and DynamoDB table)

Wait for the health check to pass (~60 s on first run while the embedding model loads):

```bash
curl http://localhost:8000/health
```

### Run without Docker

```bash
# Requires LocalStack already running, or real AWS credentials
uvicorn app.main:app --reload
```

### Tests

```bash
pytest
```

### Ingest sample documents

```bash
python scripts/ingest_sample_docs.py   # pushes PDFs from data/ into the running API
```

---

## Streamlit UI

A browser-based UI for interacting with the API without writing any code. It is built with [Streamlit](https://streamlit.io) and lives in [`streamlit_app/`](streamlit_app/).

**Four pages:**

| Page | What it does |
|---|---|
| **Documents** | Drag-and-drop PDF upload; calls `POST /ingest`, polls `GET /status/{job_id}`, and shows per-document chunk counts and estimated cost |
| **Query** | Natural-language Q&A against any loaded document; displays the answer with page-level citations and per-call latency / token / cost metadata |
| **Extract** | Structured field extraction (P&L, balance sheet, or insurance policy schemas); results shown in a two-column table with color-coded positive/negative values |
| **Summarize** | Executive summary with configurable length; highlights detected risk flags and displays RAGAS faithfulness / relevancy scores |

### Run the UI

Make sure the FastAPI backend is already running (see [Local Development](#local-development)), then:

```bash
streamlit run streamlit_app/app.py
```

The UI opens at `http://localhost:8501`. It reads `API_BASE_URL` and `API_KEY` from the `.env` file automatically.

---

## API Reference

All endpoints require the header `X-API-Key: <your API_KEY>`.

Interactive docs are available at `http://localhost:8000/docs`.

---

### `GET /health`

Returns service status and index size. No auth required.

```bash
curl http://localhost:8000/health
```

```json
{
  "status": "ok",
  "index_size": 142,
  "dynamodb_table": "financial-doc-jobs",
  "faiss_index_path": "./data/faiss_index"
}
```

---

### `POST /ingest`

Upload a PDF for background ingestion. Returns a `job_id` immediately.

```bash
curl -X POST http://localhost:8000/ingest \
  -H "X-API-Key: your-secret-api-key" \
  -F "file=@data/sample/pnl_txnv_2023.pdf"
```

```json
{
  "job_id": "3f7a1b2c-...",
  "status": "queued",
  "message": "Ingestion job queued"
}
```

---

### `GET /status/{job_id}`

Poll ingestion progress. `status` progresses: `queued` → `processing` → `done` (or `failed`).

```bash
curl http://localhost:8000/status/3f7a1b2c-... \
  -H "X-API-Key: your-secret-api-key"
```

```json
{
  "job_id": "3f7a1b2c-...",
  "status": "done",
  "doc_id": "pnl_txnv_2023",
  "source_file": "pnl_txnv_2023.pdf",
  "num_chunks": 47,
  "error": null,
  "created_at": "2026-05-13T09:00:00Z",
  "updated_at": "2026-05-13T09:00:12Z"
}
```

---

### `POST /extract`

Extract structured financial figures from an ingested document.

```bash
curl -X POST http://localhost:8000/extract \
  -H "X-API-Key: your-secret-api-key" \
  -H "Content-Type: application/json" \
  -d '{"doc_id": "pnl_txnv_2023"}'
```

```json
{
  "doc_id": "pnl_txnv_2023",
  "extraction": {
    "revenue": 345243000.0,
    "net_income": 52698026.0,
    "total_assets": null,
    "total_liabilities": null,
    "currency": "USD",
    "period": "FY2023"
  },
  "prompt_tokens": 1842,
  "completion_tokens": 64,
  "latency_ms": 387.4,
  "cost_usd": 0.0
}
```

---

### `POST /query`

Ask a natural-language question about an ingested document.

```bash
curl -X POST http://localhost:8000/query \
  -H "X-API-Key: your-secret-api-key" \
  -H "Content-Type: application/json" \
  -d '{
    "doc_id": "pnl_txnv_2023",
    "question": "What was the gross profit margin for FY2023?"
  }'
```

```json
{
  "doc_id": "pnl_txnv_2023",
  "question": "What was the gross profit margin for FY2023?",
  "answer": "The gross profit margin for FY2023 was 58.4%, calculated from gross profit of $201,602,000 on total revenue of $345,243,000. [Source: pnl_txnv_2023.pdf, p.1]",
  "prompt_tokens": 2104,
  "completion_tokens": 58,
  "latency_ms": 412.1,
  "cost_usd": 0.0
}
```

---

### `POST /summarize`

Generate a structured executive summary with risk flags.

```bash
curl -X POST http://localhost:8000/summarize \
  -H "X-API-Key: your-secret-api-key" \
  -H "Content-Type: application/json" \
  -d '{"doc_id": "pnl_txnv_2023"}'
```

```json
{
  "doc_id": "pnl_txnv_2023",
  "summary": "1. OVERVIEW: Rodriguez, Figueroa and Sanchez Technologies reported strong FY2023 results...\n2. KEY METRICS:\n- Total Revenue: $345,243,000\n- Net Income: $52,698,026\n- Gross Profit Margin: 58.4%\n3. RISK FLAGS:\n⚠️ Operating expenses grew 12% YoY, outpacing revenue growth of 8%\n4. CONCLUSION: Solid profitability with margin pressure to watch.",
  "risk_flags": [
    "Operating expenses grew 12% YoY, outpacing revenue growth of 8%"
  ],
  "prompt_tokens": 3210,
  "completion_tokens": 312,
  "latency_ms": 891.3,
  "cost_usd": 0.0
}
```

---

## AWS Deployment

### Infrastructure overview

```
EC2 (t3.small)              S3 bucket
┌──────────────────┐         ┌───────────────────────────┐
│  Docker          │ ──────► │  /pdfs/          (raw)    │
│  container       │ ◄─────  │  /faiss-index/  (index)   │
└──────────────────┘         └───────────────────────────┘
         │
         ▼
DynamoDB table               CloudWatch
financial-doc-jobs  ───────► /financial-doc-intelligence/llm-calls
```

### IAM permissions

Attach the following policy to the EC2 instance role (see `infrastructure/aws/iam_policy.json`):

```json
{
  "Effect": "Allow",
  "Action": [
    "s3:GetObject", "s3:PutObject", "s3:ListBucket",
    "dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:UpdateItem", "dynamodb:Query",
    "cloudwatch:PutMetricData",
    "logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"
  ],
  "Resource": "*"
}
```

### Step-by-step EC2 deploy

```bash
# 1. Launch Amazon Linux 2023 t3.small; attach the IAM role above

# 2. SSH in and install Docker
sudo yum install -y docker
sudo systemctl enable --now docker
sudo usermod -aG docker ec2-user

# 3. Clone and configure
git clone https://github.com/your-org/financial-doc-intelligence
cd financial-doc-intelligence
cp .env.example .env
# Edit .env — set GROQ_API_KEY, S3_BUCKET_NAME, DYNAMODB_TABLE, API_KEY

# 4. Create AWS resources (one-time)
aws s3 mb s3://financial-doc-intelligence --region us-east-1
aws dynamodb create-table \
  --table-name financial-doc-jobs \
  --attribute-definitions AttributeName=job_id,AttributeType=S \
  --key-schema AttributeName=job_id,KeyType=HASH \
  --billing-mode PAY_PER_REQUEST \
  --region us-east-1

# 5. Build and start
#    Set FAISS_S3_KEY_PREFIX to have the container pull the index from S3 on startup
FAISS_S3_KEY_PREFIX=faiss-index \
docker compose -f infrastructure/docker/docker-compose.prod.yml up -d

# 6. Verify
curl http://localhost:8000/health
```

### Production environment variables

| Variable | Required | Description |
|---|---|---|
| `GROQ_API_KEY` | Yes | Groq API key |
| `AWS_REGION` | Yes | e.g. `us-east-1` |
| `S3_BUCKET_NAME` | Yes | S3 bucket for PDFs and FAISS snapshots |
| `DYNAMODB_TABLE` | Yes | DynamoDB table name |
| `API_KEY` | Yes | Secret for `X-API-Key` header auth |
| `FAISS_INDEX_PATH` | No | Defaults to `./data/faiss_index` |
| `FAISS_S3_KEY_PREFIX` | No | Set to load the FAISS index from S3 on container startup |
| `LOG_LEVEL` | No | Defaults to `INFO` |

---

## LLMOps & Monitoring

### Cost tracking

Every LLM call returns `prompt_tokens`, `completion_tokens`, `latency_ms`, and `cost_usd` in the API response. Costs are computed in [app/utils/cost_tracker.py](app/utils/cost_tracker.py) using per-model pricing tables (Groq's free-tier models currently cost $0).

### CloudWatch metrics

[llmops/monitoring/cloudwatch.py](llmops/monitoring/cloudwatch.py) emits 5 custom metrics to the `FinancialDocIntelligence` namespace (well within CloudWatch's free-tier limit of 10):

| Metric | Unit | Description |
|---|---|---|
| `query_latency_ms` | Milliseconds | Per-call LLM latency |
| `tokens_used` | Count | Total tokens (prompt + completion) |
| `estimated_cost_usd` | None | USD cost per call |
| `extraction_accuracy` | None | 0–1 accuracy score from evaluation |
| `requests_per_minute` | Count/Second | Throughput |

All LLM call logs are sent as structured JSON to CloudWatch Logs under `/financial-doc-intelligence/llm-calls`, in daily streams (`YYYY/MM/DD`). No log agent or sidecar needed — boto3 pushes directly using the EC2 instance role.

Usage in application code:

```python
from llmops.monitoring.cloudwatch import CloudWatchMetricsLogger

cw = CloudWatchMetricsLogger()
cw.log_llm_call(llm_call_log)           # 3 metrics + structured log entry
cw.record_extraction_accuracy(0.87)     # accuracy metric
cw.create_dashboard("FinDocIntel")      # 5-panel CloudWatch dashboard
```

### RAGAS evaluation

Run offline evaluation against the 30-question golden set in `data/eval/golden_qa.json`:

```bash
# Full run against all 30 questions
python -m llmops.evaluation.ragas_eval

# Fail if any metric drops below 0.7 (use in CI)
python -m llmops.evaluation.ragas_eval --threshold 0.7

# Quick 5-question smoke test
python -m llmops.evaluation.ragas_eval --threshold 0.6 --limit 5
```

Three RAGAS metrics are measured:

| Metric | What it measures |
|---|---|
| **faithfulness** | Does the answer stick to the retrieved context? |
| **answer_relevancy** | Does the answer address the question? |
| **context_recall** | Did retrieval surface all facts needed to answer? |

Results are saved to `llmops/evaluation/results/ragas_<timestamp>.json`.

---

## Sample Output

### Extraction — P&L statement

```json
{
  "extraction": {
    "revenue": 345243000.0,
    "net_income": 52698026.0,
    "total_assets": null,
    "total_liabilities": null,
    "currency": "USD",
    "period": "FY2023"
  },
  "latency_ms": 387,
  "cost_usd": 0.0
}
```

### Query — natural-language answer with citation

```
The gross profit margin for FY2023 was 58.4%, calculated from gross profit
of $201,602,000 on total revenue of $345,243,000.
[Source: pnl_txnv_2023.pdf, p.1]
```

### Summarize — executive summary with structured risk flags

```
1. OVERVIEW
   Rodriguez, Figueroa and Sanchez Technologies is a mid-market tech firm
   that reported FY2023 total revenue of $345.2M, up 8% YoY.

2. KEY METRICS
   • Revenue:              $345,243,000
   • Net Income:            $52,698,026
   • Gross Profit Margin:         58.4%
   • Operating Margin:            21.3%

3. RISK FLAGS
   ⚠️ Operating expenses grew 12% YoY, outpacing revenue growth of 8%
   ⚠️ R&D spend declined 4% — may signal reduced innovation investment

4. CONCLUSION
   Solid profitability but rising opex and falling R&D spend warrant
   close monitoring in the next reporting period.
```

### RAGAS evaluation report

```json
{
  "timestamp": "20260513T120000Z",
  "num_questions": 30,
  "aggregate": {
    "faithfulness": 0.8312,
    "answer_relevancy": 0.7904,
    "context_recall": 0.7143
  }
}
```
