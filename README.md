# SudoDev

SudoDev is an autonomous AI Software Engineer capable of solving complex coding tasks, refactoring code, and debugging issues. It combines a recursive Feedback Loop for self-correction with a Smart Context Search engine and an isolated Docker runtime to operate effectively on large codebases.

---

## System Architecture

The system uses a decoupled architecture with a React-based frontend, a FastAPI backend API, a Redis message broker, and Celery background worker processes.

```mermaid
graph TD
    User[User Browser] -->|HTTP Port 3000| UI[Client Layer - Next.js]
    UI -->|API Requests Port 8000| API[FastAPI Gateway]
    API -->|Enqueue Task| Redis[Redis Broker and Store]
    Redis -->|Pop Task| Worker[Celery Worker]
    Worker -->|Execute Agent| Agent[Improved Agent Engine]
    
    Agent -->|1. Locate| Context[Context Search AST]
    Agent -->|2. Reproduce| Repro[Reproduction Script Engine]
    Agent -->|3. Fix| Feedback[Feedback Loop Engine]
    Feedback -->|4. Verify| Verification[Test Runner and Pytest]
    
    Repro -->|Run| Sandbox[Containerized Docker Sandbox]
    Feedback -->|Apply Patch| Sandbox
    Verification -->|Execute Tests| Sandbox
    
    Context -->|Query| Groq[Groq API - Llama 3.3]
    Repro -->|Prompt| Groq
    Feedback -->|Prompt| Groq
```

### Key Design Decisions
- **Async Task Queue Architecture**: Decoupled task queue using Redis and Celery ensures long-running agent jobs execute asynchronously without HTTP gateway timeouts.
- **Recursive Feedback Loop**: The agent writes code, runs it inside the container, captures error tracebacks, and self-corrects iteratively across multiple attempts.
- **Smart Context Search**: Uses AST (Abstract Syntax Tree) parsing combined with LLM-based relevance scoring to extract critical code sections from large files without vector database overhead.
- **Sandboxed Execution & State Reset**: Every agent run happens inside an isolated Docker container with automated working tree resets (`git reset --hard HEAD && git clean -fd`) to prevent cross-run state pollution.

---

## Key Features

- **Dual Mode Operation**:
  - **SWE-bench Mode**: Evaluates against benchmark repository issues.
  - **GitHub Mode**: Connects to any public repository to resolve reported issues.
- **Deep Debugging**: Auto-generates reproduction scripts to confirm bugs before writing patches.
- **Context-Aware Extraction**: Intelligently extracts relevant classes and functions from large files to fit LLM context limits.
- **Live HUD Observation**: Real-time streaming of logs, terminal outputs, and execution steps to the user interface.

---

## Tech Stack

- **Frontend**: Next.js (App Router), React, Tailwind CSS
- **Backend API**: Python, FastAPI
- **Task Queue & Broker**: Celery, Redis
- **AI Models**: Groq (Llama 3.3 70B, Llama 3.1 8B, Mixtral 8x7b)
- **Code Analysis**: Python AST
- **Containerization**: Docker, Docker Compose

---

## Getting Started

### Environment Setup

Create a `.env` file in the root directory:

```env
GROQ_API_KEY=your_groq_api_key_here
REDIS_URL=redis://redis:6379/0
```

### Running with Docker Compose

To start all services (Frontend, Backend, Celery Worker, Redis):

```bash
docker compose up --build -d
```

The application will be accessible at:
- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000`
- API Documentation: `http://localhost:8000/docs`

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

Apache-2.0 License. See [LICENSE](LICENSE) for more information.
