# SudoDev

SudoDev is an autonomous AI software engineer capable of resolving real-world GitHub issues and SWE-bench benchmark tasks. It combines AST-guided context search, automated reproduction script generation, iterative feedback-driven patching, and sandboxed Docker container execution.

Live Application: [https://sudodev-ai.duckdns.org](https://sudodev-ai.duckdns.org)
API Documentation: [https://sudodev-ai.duckdns.org/docs](https://sudodev-ai.duckdns.org/docs)

---

## System Architecture

The application uses an asynchronous, decoupled architecture to handle long-running agent workflows without connection timeouts.

```mermaid
graph TD
    User[Client Browser] -->|HTTPS| Nginx[Nginx Reverse Proxy]
    Nginx -->|Port 3000| UI[Frontend - Next.js]
    Nginx -->|Port 8000 /api| API[FastAPI Gateway]
    
    API -->|Enqueue Task| Redis[(Redis Broker)]
    Redis -->|Pop Task| Worker[Celery Worker]
    
    Worker -->|Execute| Agent[Agent Engine]
    Agent -->|1. Locate Context| Context[AST Parser]
    Agent -->|2. Reproduce Bug| Repro[Reproduction Engine]
    Agent -->|3. Generate Patch| Patch[Feedback Loop Engine]
    Agent -->|4. Verify Fix| Verify[Test Runner]
    
    Context -->|Inference| Groq[Groq API - Llama 3.3]
    Repro -->|Run Script| Sandbox[Docker Sandbox]
    Patch -->|Apply Diff| Sandbox
    Verify -->|Run Pytest| Sandbox
```

### Architecture Highlights

- **Decoupled Task Execution**: The FastAPI gateway offloads execution tasks to a Redis queue and returns an immediate task ID. Celery worker processes handle container lifecycles and LLM calls independently.
- **AST-Based Context Localization**: Extracts targeted classes and function definitions via Python's Abstract Syntax Tree parser, minimizing token usage without requiring vector database indexing.
- **Recursive Feedback Loop**: Iteratively generates patches, applies changes inside an isolated container, captures test and traceback output, and refines fixes across multiple attempts.
- **Deterministic Sandboxing**: Executes runs in isolated Docker containers with automated working tree resets (`git checkout . && git clean -fd`) to prevent cross-task state contamination.

---

## Key Features

- **Dual-Mode Operation**:
  - **GitHub Mode**: Clones public GitHub repositories, analyzes reported issues, generates reproduction scripts, and produces validated pull request patches.
  - **SWE-bench Mode**: Evaluates performance against standardized benchmark datasets.
- **Automated Bug Reproduction**: Synthesizes standalone reproduction test scripts to confirm issue presence prior to patching.
- **Live HUD Monitoring**: Real-time status polling for execution stages, container logs, terminal outputs, and generated git diffs.
- **Lightweight Inference**: Powered by Groq-hosted open-weights models (Llama 3.3 70B, Llama 3.1 8B, Mixtral 8x7B) for low latency.

---

## Tech Stack

- **Frontend**: Next.js 14 (App Router), React, Tailwind CSS
- **Backend**: FastAPI, Uvicorn, Python 3.11
- **Task Queue & Broker**: Celery, Redis
- **LLM Provider**: Groq Cloud SDK (Llama 3.3 70B Versatile)
- **Runtime & Sandboxing**: Docker, Docker Compose, Docker SDK for Python
- **Reverse Proxy & SSL**: Nginx, Let's Encrypt (Certbot)
- **Hosting**: AWS EC2

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/run` | Dispatches an issue resolution task. Returns `task_id`. |
| `GET` | `/api/status/{task_id}` | Retrieves execution state, stage progression, logs, and final diff. |
| `GET` | `/docs` | Interactive Swagger UI API documentation. |
| `GET` | `/health` | Service health check endpoint. |

### Example Run Payload

```json
{
  "repo_url": "https://github.com/pallets/flask",
  "issue_text": "Request context is not preserved during error handling in nested blueprints",
  "mode": "github"
}
```

---

## Local Development

### Prerequisites

- Docker and Docker Compose
- Groq API Key

### Configuration

Create a `.env` file in the project root:

```env
GROQ_API_KEY=your_groq_api_key_here
REDIS_URL=redis://redis:6379/0
NEXT_PUBLIC_API_URL=http://localhost:8000
```

### Running with Docker Compose

Start all services (frontend, backend, celery worker, redis):

```bash
docker compose up --build -d
```

Service URLs:
- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000`
- API Documentation: `http://localhost:8000/docs`

---

## Production Deployment

The production setup runs on an AWS EC2 instance using Docker Compose behind an Nginx reverse proxy with SSL certificates managed by Certbot.

1. Clone the repository and configure `.env` with production keys and domain.
2. Launch containers:
   ```bash
   docker compose up --build -d
   ```
3. Configure Nginx to forward root traffic to `localhost:3000` and `/api`, `/docs`, `/openapi.json` to `localhost:8000`.
4. Provision SSL with Certbot:
   ```bash
   sudo certbot --nginx -d sudodev-ai.duckdns.org
   ```

---

## TO-DO

- [x] Bench Mode testing
- [x] Github pipeline
- [x] Docker Sandbox
- [x] AST context
- [x] Recursive feedback
- [ ] IDE-integration
- [ ] Auto PRs

## License

Apache-2.0 License. See [LICENSE](LICENSE) for details.
