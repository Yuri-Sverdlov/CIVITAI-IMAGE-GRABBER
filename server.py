#!/usr/bin/env python
"""
FastAPI server for CivitAI Image Grabber web UI
Provides REST API and SSE streaming for download progress
"""

import asyncio
import json
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional
import argparse

from fastapi import FastAPI, BackgroundTasks, HTTPException
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Import the downloader class
from civit_image_downloader import (
    CivitaiDownloader,
    DATABASE_FILENAME,
    DEFAULT_OUTPUT_DIR,
    DEFAULT_SEMAPHORE_LIMIT,
)

app = FastAPI(title="CivitAI Image Grabber API")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global state for active jobs
active_jobs: Dict[str, Dict[str, Any]] = {}
job_logs: Dict[str, list] = {}  # {job_id: [log_messages]}


# ===== Request/Response Models =====
class DownloadRequest(BaseModel):
    mode: int  # 1=username, 2=model, 3=tag, 4=model_version
    usernames: Optional[str] = None
    model_ids: Optional[str] = None
    tags: Optional[str] = None
    model_version_ids: Optional[str] = None
    quality: int = 1  # 1=SD, 2=HD
    redownload: int = 2  # 1=Yes, 2=No
    max_images: Optional[int] = None
    filter_tags: Optional[str] = None
    disable_prompt_check: bool = False
    no_videos: bool = False
    semaphore_limit: int = DEFAULT_SEMAPHORE_LIMIT
    deep_scan: bool = False


class DownloadResponse(BaseModel):
    job_id: str


class JobStatus(BaseModel):
    job_id: str
    status: str  # "running", "completed", "failed"
    downloaded: int
    skipped: int
    total: int
    error: Optional[str] = None


# ===== Helper Functions =====
def get_db_path() -> str:
    """Get path to tracking database"""
    script_dir = Path(__file__).parent
    return str(script_dir / DATABASE_FILENAME)


def log_callback_factory(job_id: str):
    """Create a callback function for logging"""

    def callback(message: str):
        if job_id not in job_logs:
            job_logs[job_id] = []
        timestamp = datetime.now().strftime("%H:%M:%S")
        job_logs[job_id].append(f"[{timestamp}] {message}")

    return callback


def progress_callback_factory(job_id: str):
    """Create a callback function for progress updates"""

    def callback(downloaded: int, skipped: int, total: int):
        if job_id in active_jobs:
            active_jobs[job_id]["downloaded"] = downloaded
            active_jobs[job_id]["skipped"] = skipped
            active_jobs[job_id]["total"] = total

    return callback


async def run_download_job(job_id: str, request: DownloadRequest):
    """Execute download job in background"""
    try:
        # Create argparse Namespace with parameters from request
        args = argparse.Namespace(
            mode=request.mode,  # Keep as int
            username=request.usernames
            if request.usernames
            else None,  # Single string, not split
            model_id=request.model_ids if request.model_ids else None,
            tags=request.tags if request.tags else None,
            model_version_id=request.model_version_ids
            if request.model_version_ids
            else None,
            quality=request.quality,
            redownload=request.redownload,
            max_images=request.max_images,
            filter_tags=request.filter_tags if request.filter_tags else None,
            disable_prompt_check="y" if request.disable_prompt_check else "n",
            no_videos=request.no_videos,
            semaphore_limit=request.semaphore_limit,
            deep_scan=request.deep_scan,
            output_dir=DEFAULT_OUTPUT_DIR,
            timeout=60,
            retries=2,
            no_sort=False,
            max_path=240,
            max_per_model=None,
        )

        # Update job status
        active_jobs[job_id]["status"] = "running"

        # Create downloader with callbacks
        downloader = CivitaiDownloader(args)
        downloader.log_callback = log_callback_factory(job_id)
        downloader.progress_callback = progress_callback_factory(job_id)

        # Run download
        await downloader.run()

        # Mark as completed
        active_jobs[job_id]["status"] = "completed"

    except Exception as e:
        active_jobs[job_id]["status"] = "failed"
        active_jobs[job_id]["error"] = str(e)
        log_callback_factory(job_id)(f"ERROR: {str(e)}")


# ===== API Endpoints =====
@app.post("/api/download", response_model=DownloadResponse)
async def start_download(request: DownloadRequest, background_tasks: BackgroundTasks):
    """Start a new download job"""
    job_id = str(uuid.uuid4())

    # Initialize job state
    active_jobs[job_id] = {
        "status": "pending",
        "downloaded": 0,
        "skipped": 0,
        "total": 0,
        "error": None,
        "created_at": datetime.now().isoformat(),
    }
    job_logs[job_id] = []

    # Start background task
    background_tasks.add_task(run_download_job, job_id, request)

    return DownloadResponse(job_id=job_id)


@app.get("/api/jobs/{job_id}/stream")
async def stream_job_progress(job_id: str):
    """SSE endpoint for real-time job progress"""
    if job_id not in active_jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    async def event_generator():
        last_log_index = 0

        while True:
            job = active_jobs.get(job_id)
            if not job:
                break

            # Send new log messages
            current_logs = job_logs.get(job_id, [])
            if len(current_logs) > last_log_index:
                for log_msg in current_logs[last_log_index:]:
                    yield f"data: {json.dumps({'type': 'log', 'text': log_msg})}\n\n"
                last_log_index = len(current_logs)

            # Send progress update
            yield f"data: {json.dumps({'type': 'progress', 'downloaded': job['downloaded'], 'skipped': job['skipped'], 'total': job['total']})}\n\n"

            # Check if job is done
            if job["status"] in ["completed", "failed"]:
                if job["status"] == "failed":
                    yield f"data: {json.dumps({'type': 'error', 'text': job.get('error', 'Unknown error')})}\n\n"
                else:
                    yield f"data: {json.dumps({'type': 'done', 'stats': {'downloaded': job['downloaded'], 'skipped': job['skipped'], 'total': job['total']}})}\n\n"
                yield "data: [DONE]\n\n"
                break

            await asyncio.sleep(0.5)  # Update every 500ms

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@app.get("/api/jobs")
async def list_jobs():
    """Get list of all jobs"""
    return {
        "jobs": [
            {"job_id": job_id, **job_data} for job_id, job_data in active_jobs.items()
        ]
    }


@app.get("/api/history")
async def get_history():
    """Get download history from SQLite database"""
    db_path = get_db_path()

    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute("""
            SELECT image_id, quality, path, download_date, target_type, target_value, checkpoint_name
            FROM tracked_images
            ORDER BY download_date DESC
            LIMIT 200
        """)

        rows = cursor.fetchall()
        conn.close()

        return {"history": [dict(row) for row in rows]}

    except sqlite3.Error as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


@app.get("/api/stats")
async def get_stats():
    """Get download statistics"""
    db_path = get_db_path()

    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()

        # Total downloaded
        cursor.execute("SELECT COUNT(*) FROM tracked_images")
        total = cursor.fetchone()[0]

        # By target type
        cursor.execute("""
            SELECT target_type, COUNT(*) as count
            FROM tracked_images
            WHERE target_type IS NOT NULL
            GROUP BY target_type
        """)
        by_type = dict(cursor.fetchall())

        conn.close()

        return {"total_downloaded": total, "by_target_type": by_type}

    except sqlite3.Error as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


@app.delete("/api/history/{image_id}")
async def delete_history_entry(image_id: str):
    """Delete a history entry (not the file)"""
    db_path = get_db_path()

    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()

        cursor.execute("DELETE FROM tracked_images WHERE image_id = ?", (image_id,))
        conn.commit()

        if cursor.rowcount == 0:
            conn.close()
            raise HTTPException(status_code=404, detail="Image not found")

        conn.close()
        return {"success": True}

    except sqlite3.Error as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


# Serve static files
static_dir = Path(__file__).parent / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


@app.get("/")
async def root():
    """Serve index.html"""
    index_file = static_dir / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return {"message": "CivitAI Image Grabber API - Web UI not found"}


if __name__ == "__main__":
    import uvicorn

    print("Starting CivitAI Image Grabber Web UI on http://localhost:8001")
    uvicorn.run(app, host="0.0.0.0", port=8001)
