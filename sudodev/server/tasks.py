import os
import json
import logging
import redis
from datasets import load_dataset
from sudodev.server.celery_app import celery_app
from sudodev.core.cache_manager import InstanceCacheManager
from sudodev.core.unified_agent import UnifiedAgent

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

def get_redis_client():
    return redis.Redis.from_url(REDIS_URL, decode_responses=True)

def save_run(redis_client, run_id, run_data):
    redis_client.set(f"sudodev:run:{run_id}", json.dumps(run_data))
    redis_client.sadd("sudodev:runs", run_id)

def get_run(redis_client, run_id):
    raw = redis_client.get(f"sudodev:run:{run_id}")
    if raw:
        return json.loads(raw)
    return None

def add_log_to_redis(redis_client, run_id, message, step=None):
    run = get_run(redis_client, run_id)
    if run:
        run["logs"].append(message)
        if step is not None:
            run["current_step"] = step
        save_run(redis_client, run_id, run)

def update_run_field(redis_client, run_id, **kwargs):
    run = get_run(redis_client, run_id)
    if run:
        run.update(kwargs)
        save_run(redis_client, run_id, run)

class RedisLogCaptureHandler(logging.Handler):
    """Logging handler that streams log records to Redis state store"""
    def __init__(self, run_id: str, r_client):
        super().__init__()
        self.run_id = run_id
        self.r_client = r_client
        self.setLevel(logging.INFO)
        formatter = logging.Formatter('%(message)s')
        self.setFormatter(formatter)
        
    def emit(self, record):
        try:
            msg = self.format(record)
            if msg.strip():
                add_log_to_redis(self.r_client, self.run_id, msg)
        except Exception:
            pass

@celery_app.task(name="sudodev.run_agent_task", bind=True)
def run_agent_task(self, run_id: str, request_data: dict):
    """Celery background task to execute the SudoDev AI agent asynchronously"""
    r_client = get_redis_client()
    
    update_run_field(r_client, run_id, status="running", message="Preparing instance...")
    
    log_handler = RedisLogCaptureHandler(run_id, r_client)
    root_logger = logging.getLogger()
    root_logger.addHandler(log_handler)
    
    if os.path.exists("/app"):
        cache_dir = os.getenv("SWEBENCH_CACHE_DIR", "/app/cache/swebench")
    else:
        cache_dir = os.getenv("SWEBENCH_CACHE_DIR", "./cache/swebench")
        
    cache_manager = InstanceCacheManager(cache_dir)
    mode = request_data.get("mode")
    
    try:
        if mode == "swebench":
            instance_id = request_data.get("instance_id")
            add_log_to_redis(r_client, run_id, f"[INIT] Loading issue {instance_id}...", 0)
            
            swe_bench_dataset = load_dataset("princeton-nlp/SWE-bench_Lite", split="test")
            issue = next((item for item in swe_bench_dataset if item["instance_id"] == instance_id), None)
            
            if not issue:
                raise FileNotFoundError(f"Instance {instance_id} not found in SWE-bench dataset")
                
            add_log_to_redis(r_client, run_id, f"[CACHE] Checking cache for {instance_id}...", 0)
            if not cache_manager.is_instance_cached(instance_id):
                add_log_to_redis(r_client, run_id, f"[CACHE] Instance not cached, downloading from SWE-bench...", 0)
                update_run_field(r_client, run_id, message="Downloading instance environment...")
                
                if not cache_manager.download_instance(instance_id):
                    raise Exception(f"Failed to download instance {instance_id}")
                    
                add_log_to_redis(r_client, run_id, "[CACHE] Instance cached successfully ✓", 0)
            else:
                add_log_to_redis(r_client, run_id, "[CACHE] Using cached instance ✓", 0)
                
            agent = UnifiedAgent(mode="swebench", issue_data=issue)
            
        elif mode == "github":
            github_url = request_data.get("github_url")
            branch = request_data.get("branch", "main")
            issue_desc = request_data.get("issue_description") or request_data.get("problem_statement")
            
            add_log_to_redis(r_client, run_id, "[INIT] Processing GitHub repository...", 0)
            add_log_to_redis(r_client, run_id, f"[REPO] URL: {github_url}", 0)
            add_log_to_redis(r_client, run_id, f"[REPO] Branch: {branch}", 0)
            
            add_log_to_redis(r_client, run_id, "[BUILD] Building Docker image (this may take a few minutes)...", 0)
            update_run_field(r_client, run_id, message="Cloning repository and building environment...")
            
            repo_name = github_url.split('/')[-1].replace('.git', '')
            agent = UnifiedAgent(
                mode="github",
                github_url=github_url,
                branch=branch,
                issue_description=issue_desc,
                repo_name=repo_name
            )
            add_log_to_redis(r_client, run_id, "[BUILD] Docker image built successfully ✓", 0)
        else:
            raise ValueError(f"Unknown mode: {mode}")
            
        add_log_to_redis(r_client, run_id, "[AGENT] Starting analysis...", 1)
        update_run_field(r_client, run_id, message="Agent is analyzing the issue...")
        
        success = agent.run()
        
        patch = ""
        if success:
            patch = agent.get_patch()
            
        if success:
            add_log_to_redis(r_client, run_id, "[COMPLETE] Fix generated successfully ✓", 5)
            update_run_field(r_client, run_id, status="completed", message="Fix generated successfully", patch=patch)
        else:
            add_log_to_redis(r_client, run_id, "[ERROR] Agent could not generate a fix")
            update_run_field(r_client, run_id, status="failed", message="Agent could not resolve the issue")
            
    except Exception as e:
        error_msg = str(e)
        add_log_to_redis(r_client, run_id, f"[ERROR] {error_msg}")
        update_run_field(r_client, run_id, status="failed", message=f"Error: {error_msg}")
        import traceback
        traceback.print_exc()
    finally:
        root_logger.removeHandler(log_handler)
