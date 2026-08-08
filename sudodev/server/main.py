from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import uuid
import logging
import os
from datetime import datetime

from sudodev.server.models import AgentRunRequest, AgentRunResponse, AgentStatusResponse
from sudodev.server.routes.ide import router as ide_router
from sudodev.server.tasks import get_redis_client, save_run, get_run, run_agent_task

swe_bench_dataset = None
cache_manager = None


def load_swebench():
    global swe_bench_dataset, cache_manager
    if swe_bench_dataset is not None:
        return True

    try:
        from datasets import load_dataset
        from sudodev.core.cache_manager import InstanceCacheManager

        print("Loading SWE-bench dataset...")
        swe_bench_dataset = load_dataset("princeton-nlp/SWE-bench_Lite", split="test")
        print(f"Loaded {len(swe_bench_dataset)} issues from SWE-bench")

        if os.path.exists("/app"):
            cache_dir = os.getenv("SWEBENCH_CACHE_DIR", "/app/cache/swebench")
        else:
            cache_dir = os.getenv("SWEBENCH_CACHE_DIR", "./cache/swebench")

        cache_manager = InstanceCacheManager(cache_dir)
        print(f"Cache manager initialized at {cache_dir}")
        return True

    except Exception as e:
        print(f"SWE-bench dataset not available: {e}")
        print("SWE-bench mode will be disabled. GitHub mode is still available.")
        return False


app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ide_router)

@app.get("/")
def root():
    swebench_available = swe_bench_dataset is not None
    modes = ["github"]
    if swebench_available:
        modes.insert(0, "swebench")

    return {
        "message": "SudoDev API",
        "version": "0.2.0",
        "modes": modes,
        "swebench_available": swebench_available
    }

@app.post("/api/run")
def start_run(request: AgentRunRequest):
    run_id = str(uuid.uuid4())
    r_client = get_redis_client()
    
    run_data = {
        "run_id": run_id,
        "status": "pending",
        "mode": request.mode,
        "instance_id": request.instance_id if request.mode == "swebench" else None,
        "github_url": request.github_url if request.mode == "github" else None,
        "problem_statement": request.problem_statement or request.issue_description,
        "created_at": datetime.now().isoformat(),
        "logs": [],
        "current_step": 0,
        "patch": "",
        "message": "Initializing background task..."
    }
    
    save_run(r_client, run_id, run_data)
    
    # Dispatch task to Celery worker queue
    req_dict = request.model_dump() if hasattr(request, "model_dump") else request.dict()
    run_agent_task.delay(run_id, req_dict)
    
    return AgentRunResponse(
        run_id=run_id,
        status="pending",
        message=f"Started {request.mode} mode agent run via Celery worker"
    )

@app.get("/api/status/{run_id}")
def get_status(run_id: str):
    r_client = get_redis_client()
    run = get_run(r_client, run_id)
    
    if not run:
        return {"error": "Run not found"}
    
    return AgentStatusResponse(
        run_id=run_id,
        status=run["status"],
        message=run.get("message"),
        logs=run.get("logs", []),
        current_step=run.get("current_step", 0),
        patch=run.get("patch", "")
    )

@app.get("/api/runs")
def list_runs():
    r_client = get_redis_client()
    run_ids = r_client.smembers("sudodev:runs")
    
    runs_list = []
    for rid in run_ids:
        run = get_run(r_client, rid)
        if run:
            runs_list.append({
                "run_id": rid,
                "mode": run.get("mode"),
                "status": run.get("status"),
                "created_at": run.get("created_at")
            })
            
    return {"runs": runs_list}

@app.get("/api/cache/status")
def cache_status():
    if not load_swebench():
        return {"error": "SWE-bench not available", "cached_instances": [], "total_cached": 0}
    return cache_manager.get_cache_info()

@app.delete("/api/cache/clear")
def clear_cache(instance_id: str = None):
    if not load_swebench():
        return {"error": "SWE-bench not available"}
    cache_manager.clear_cache(instance_id)
    return {"message": f"Cache cleared for {instance_id}" if instance_id else "All cache cleared"}

@app.get("/api/docker/status/{instance_id}")
def docker_image_status(instance_id: str):
    if not load_swebench():
        return {"instance_id": instance_id, "image_exists": False, "cached": False}
    return cache_manager.get_docker_image_status(instance_id)

@app.post("/api/docker/build/{instance_id}")
def build_docker_image(instance_id: str):
    if not load_swebench():
        return {"success": False, "instance_id": instance_id, "message": "SWE-bench not available"}

    status = cache_manager.get_docker_image_status(instance_id)

    if status["image_exists"]:
        print(f"Docker image already exists for {instance_id}")
        return {
            "success": True,
            "instance_id": instance_id,
            "message": "Docker image already exists",
            "already_exists": True
        }

    try:
        result = cache_manager.build_docker_image(instance_id)
        return result
    except Exception as e:
        logging.error(f"Build failed for {instance_id}: {e}")
        return {
            "success": False,
            "instance_id": instance_id,
            "message": str(e),
            "error": str(e)
        }

@app.get("/api/instances")
def list_swebench_instances():
    if not load_swebench():
        return {"instances": [], "total": 0, "message": "SWE-bench not available"}

    instances = []
    for item in swe_bench_dataset:
        instances.append({
            "instance_id": item["instance_id"],
            "repo": item.get("repo", ""),
            "has_docker": cache_manager._docker_image_exists(item["instance_id"])
        })
    return {"instances": instances, "total": len(instances)}
