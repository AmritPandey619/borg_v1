from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Dict, Optional
import os
import logging
from dotenv import load_dotenv
from borg import Borg
from utils.logger import setup_logger
from pymongo import MongoClient
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor
import psutil
import schedule
import time
import asyncio
import threading
import uvicorn
from config.config_reader import ConfigReader
from contextlib import asynccontextmanager

# Load environment variables
load_dotenv()

# Initialize logger
logger = setup_logger(__name__)

# Create FastAPI app instance
app = FastAPI()

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    global borg, config_reader, mongo_client, db, chat_collection, sessions_collection, thread_pool
    
    # Singleton Borg instance
    borg = Borg()
    config_reader = ConfigReader()
    
    # MongoDB Setup
    MONGO_HOST = config_reader.get_or_default("MONGO_HOST", "localhost")
    MONGO_PORT = config_reader.get_or_default_int("MONGO_PORT", 27017)
    MONGO_DB = config_reader.get_or_default("MONGO_DB", "chat_db")
    
    try:
        mongo_client = MongoClient(host=MONGO_HOST, port=MONGO_PORT)
        mongo_client.server_info()
        logger.info(f"Connected to local MongoDB at {MONGO_HOST}:{MONGO_PORT}")
    except Exception as e:
        logger.error(f"Failed to connect to MongoDB: {str(e)}")
        raise

    db = mongo_client[MONGO_DB]
    chat_collection = db["chat_history"]
    sessions_collection = db["sessions"]

    cpu_count = os.cpu_count() or 1  # Fallback to 1 if cpu_count is None
    MAX_WORKERS = config_reader.get_or_default_int("MAX_WORKERS", cpu_count)
    logger.info(f"Initializing thread pool with {MAX_WORKERS} workers (CPU cores: {cpu_count})")
    thread_pool = ThreadPoolExecutor(max_workers=MAX_WORKERS)

    # Background Task: Scheduler for cleaning old messages
    SCHEDULER_INTERVAL = config_reader.get_or_default_int("SCHEDULER_INTERVAL", 10)  # Run cleanup every 10 mins
    TIME_DIFFERENCE = config_reader.get_or_default_int("TIME_DIFFERENCE", 10)  # Delete messages older than 10 mins
    MAX_DELETE_LIMIT = config_reader.get_or_default_int("MAX_DELETE_LIMIT", 10)


    def delete_old_chats():
        """Deletes old chats and sessions"""
        cpu_before = psutil.cpu_percent(interval=1)
        time_threshold = datetime.utcnow() - timedelta(minutes=TIME_DIFFERENCE)

        old_chats = chat_collection.delete_many({"timestamp": {"$lt": time_threshold}})
        old_sessions = sessions_collection.delete_many({"created_at": {"$lt": time_threshold}})

        logger.info(f"Deleted {old_chats.deleted_count} old chats & {old_sessions.deleted_count} old sessions")
        cpu_after = psutil.cpu_percent(interval=1)

        logger.info(f"CPU Usage Before: {cpu_before}%, After: {cpu_after}%")

    # Run Scheduler in a Background Thread
    def run_scheduler():
        while True:
            schedule.run_pending()
            time.sleep(60)  

    schedule.every(SCHEDULER_INTERVAL).minutes.do(delete_old_chats)
    # Start scheduler in a separate thread
    scheduler_thread = threading.Thread(target=run_scheduler, daemon=True)
    scheduler_thread.start()

    async def process_chat(user_message: str):
        """Executes chat processing in a separate thread."""
        try:
            loop = asyncio.get_running_loop()
            result = await loop.run_in_executor(thread_pool, borg.execute, user_message, "abcd", "abab")
            logger.info("Chat processing completed successfully")
            return result
        except Exception as e:
            logger.error(f"Error in chat processing: {str(e)}")
            raise

    @app.get("/")
    async def serve_homepage():
        print("Serving homepage")
        return FileResponse("static/index.html")

    @app.post("/generate")
    async def generate_chat(request: Request):
        """Handles chat generation using Borg"""
        try:
            data = await request.json()
            session_id = request.headers.get("Session-ID", None)
            user_message = data.get('message', '').strip()
            model_choice = data.get('model', 'gemini-pro')
            # if not user_message:
            #     raise HTTPException(status_code=400, detail="Message cannot be empty")

            if session_id is None or session_id == "null":
                session_id = os.urandom(16).hex()
                session_title = "Untitled session"  # Default title for new session
                sessions_collection.insert_one({
                    "session_id": session_id,
                    "title": session_title,
                    "created_at": datetime.now()
                })
            else:
                # Check if the session already exists
                session = sessions_collection.find_one({"session_id": session_id})
                if not session:
                    return HTTPException(status_code=400, detail="Invalid session ID"), 400
                session_title = session.get("title", "Untitled session")  
                print(session_title)
            if not user_message:
                return {"session_id": session_id}
            
            # current_thread = threading.current_thread()
            # logger.info(f"Processing request in Thread ID: {current_thread.ident}, Name: {current_thread.name}")
            # Use ThreadPoolExecutor to execute Borg
            graph_response = await process_chat(user_message)

            timestamp = datetime.now()
            user_msg = {
                "session_id": session_id,
                "role": "user",
                "content": user_message,
                "timestamp": timestamp
            }
            chat_collection.insert_many([user_msg, {"session_id": session_id, "role": "bot", "content": graph_response, "timestamp": timestamp + timedelta(milliseconds=1)}])
            if session_title == "Untitled session":
                first_message = chat_collection.find_one(
                    {"session_id": session_id, "role": "user"},
                    sort=[("timestamp", 1)]
                )
                if first_message and first_message["_id"] == user_msg["_id"]:
                    max_length = 20
                    truncated_message = user_message[:max_length] + "..." if len(user_message) > max_length else user_message
                    sessions_collection.update_one(
                        {"session_id": session_id},
                        {"$set": {"title": truncated_message}}
                    )

            return {"content": graph_response, "session_id": session_id}
        
        except Exception as e:
            logger.error(f"Error processing chat: {str(e)}")
            raise HTTPException(status_code=500, detail="An error occurred while processing the request")

    @app.get("/sessions")
    async def get_sessions():
        """Fetches chat sessions"""
        try:
            sessions = list(sessions_collection.find({}, {"_id": 0, "session_id": 1, "title": 1} ).sort("created_at", -1))
            return sessions
        except Exception as e:
            logger.error(f"Error fetching sessions: {str(e)}")
            raise HTTPException(status_code=500, detail="Failed to fetch sessions")

    @app.get("/history")
    async def get_chat_history(request: Request):
        """Fetch chat history for a session"""
        try:
            session_id = request.headers.get("Session-ID")
            if not session_id:
                return []

            chat_history = list(chat_collection.find(
                {"session_id": session_id}, 
                {"_id": 0, "content": 1, "role": 1, "timestamp": 1}
            ).sort("timestamp", 1))
            
            # Convert timestamps to ISO format
            for message in chat_history:
                if "timestamp" in message:
                    message["timestamp"] = message["timestamp"].isoformat()        
            
            return chat_history
        except Exception as e:
            logger.error(f"Error fetching history: {str(e)}")
            raise HTTPException(status_code=500, detail="Failed to fetch chat history")
        
    @app.delete("/sessions/{session_id}")
    async def delete_session(session_id: str):
        try:
            # Delete the session
            result = sessions_collection.delete_one({"session_id": session_id})
            if result.deleted_count == 0:
                raise HTTPException(status_code=404, detail="Session not found")
            
            # Delete all chat messages for this session
            chat_collection.delete_many({"session_id": session_id})
            
            logger.info(f"Deleted session {session_id} and its chat history")
            return {"message": "Session deleted successfully"}
        except Exception as e:
            logger.error(f"Error deleting session: {str(e)}")
            raise HTTPException(status_code=500, detail="Failed to delete session")

    # Cleanup on shutdown
    # @app.on_event("shutdown")
    # def shutdown_event():
    #     thread_pool.shutdown(wait=True)
    #     mongo_client.close()
    #     logger.info("Application shutdown, resources cleaned")

    yield
    # Shutdown
    thread_pool.shutdown(wait=True)
    mongo_client.close()
    logger.info("Application shutdown, resources cleaned")

# Update app with lifespan
app = FastAPI(lifespan=lifespan)

# Enable CORS again after app recreation
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files again after app recreation
app.mount("/static", StaticFiles(directory="static"), name="static")

if __name__ == "__main__":
    uvicorn.run("ui-server:app", host="0.0.0.0", port=5000, workers=4, reload=True)
