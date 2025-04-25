from flask import Flask,  render_template, request, jsonify
from flask_cors import CORS
# import google.generativeai as genai
import os
from dotenv import load_dotenv
import logging
from borg import Borg
from utils.logger import setup_logger
# from flask_session import Session
import schedule
import time
import threading
from pymongo import MongoClient
from datetime import datetime, timedelta
import psutil
from config.config_reader import ConfigReader

# import redis

load_dotenv()
logger = setup_logger(__name__)

app = Flask(__name__)
borg = Borg()
CORS(app)  
config_reader = ConfigReader()

logging.basicConfig(level=logging.INFO)

mongo_uri = os.getenv("MONGO_URI", "mongodb+srv://amritpandey610:3rSmW2J5DRlxYyHv@cluster0.6dv6j.mongodb.net/")  # MongoDB connection URI
mongo_client = MongoClient(mongo_uri)
db = mongo_client["chat_db"]  # Database name
chat_collection = db["chat_history"] 
sessions_collection = db["sessions"]

MAX_DELETE_LIMIT = config_reader.get_or_default_int("MAX_DELETE_LIMIT", 10)
TIME_DIFFERENCE = config_reader.get_or_default_int("TIME_DIFFERENCE", 10)
SCHEDULER_INTERVAL = config_reader.get_or_default_int("SCHEDULER_INTERVAL", 10)

@app.route("/")
def index():
    return render_template("index.html")

@app.route('/sessions', methods=['GET'])
def get_sessions():
    try:
        # Retrieve all sessions with their titles from MongoDB
        sessions = list(sessions_collection.find({}, {"_id": 0, "session_id": 1, "title": 1} ).sort("created_at", -1))
        return jsonify(sessions)
    except Exception as e:
        logger.error(f"Error fetching sessions: {str(e)}")
        return jsonify({"error": "Failed to fetch sessions"}), 500

@app.route('/sessions/<session_id>', methods=['DELETE'])
def delete_session(session_id):
    try:
        # Delete the session
        result = sessions_collection.delete_one({"session_id": session_id})
        if result.deleted_count == 0:
            return jsonify({"error": "Session not found"}), 404
            
        # Delete all chat messages for this session
        chat_collection.delete_many({"session_id": session_id})
        
        logger.info(f"Deleted session {session_id} and its chat history")
        return jsonify({"message": "Session deleted successfully"})
    except Exception as e:
        logger.error(f"Error deleting session: {str(e)}")
        return jsonify({"error": "Failed to delete session"}), 500

@app.route('/history', methods=['GET'])
def get_chat_history():
    try:
        session_id = request.headers.get("Session-ID")
        if not session_id:
            return jsonify([])  # Return empty list if no session ID

        # Retrieve chat history from MongoDB
        chat_history = list(chat_collection.find(
            {"session_id": session_id}, 
            {"_id": 0, "content": 1, "role": 1, "timestamp": 1}
        ).sort("timestamp", 1))
        
        # Convert timestamps to ISO format
        for message in chat_history:
            if "timestamp" in message:
                message["timestamp"] = message["timestamp"].isoformat()
                
        return jsonify(chat_history)
    except Exception as e:
        logger.error(f"Error fetching chat history: {str(e)}")
        return jsonify({"error": "Failed to fetch chat history"}), 500

@app.route('/generate', methods=['POST'])
def chat_endpoint():
    try:
        data = request.get_json()
        session_id = request.headers.get("Session-ID", None)
        a=session_id
        user_message = data.get('message', '').strip()
        model_choice = data.get('model', 'gemini-pro')
        print('session',a)
        # if not user_message:
        #     return jsonify({"error": "Empty message received"}), 400
        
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
                return jsonify({"error": "Invalid session ID"}), 400
            session_title = session.get("title", "Untitled session")  
            print(session_title)

        if not user_message:
            return jsonify({"session_id": session_id})
        
        graph_response = borg.execute(user_message,"abcd","abab")
        # graph_response="hey this is a demo."
    
        user_msg = {
            "session_id": session_id,
            "role": "user",
            "content": user_message,
            "timestamp": datetime.utcnow()
        }
        chat_collection.insert_one(user_msg)

        logger.info("Final response: %s", graph_response)
        # print("Session",type(a))
        bot_msg = {
            "session_id": session_id,
            "role": "bot",
            "content": graph_response,
            "timestamp": datetime.now()
        }
        chat_collection.insert_one(bot_msg)

        # Only update title if it's the first message in the session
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

        return jsonify({
            "content": graph_response, 
            "session_id": session_id,
            "timestamp": bot_msg["timestamp"].isoformat()
        })
    
    except Exception as e:
        logging.error(f"Error processing request: {str(e)}")
        return jsonify({
            "error": "An error occurred while processing your request"
        }), 500

def delete_old_chats():
    cpu_before = psutil.cpu_percent(interval=1)
    
    # Calculate the time threshold for old chats and sessions
    time_difference = datetime.now() - timedelta(minutes=TIME_DIFFERENCE)

    # Get the active session ID from the request headers
    active_session_id = request.headers.get("Session-ID") if request else None

    # Delete old chat messages
    old_message_count = chat_collection.count_documents({"timestamp": {"$lt": time_difference}})
    if old_message_count > 0:
        # Exclude messages from active session
        query = {
            "timestamp": {"$lt": time_difference},
            "session_id": {"$ne": active_session_id} if active_session_id else {}
        }
        old_messages = chat_collection.find(query).limit(MAX_DELETE_LIMIT)
        message_ids = [msg["_id"] for msg in old_messages]
        
        result = chat_collection.delete_many({"_id": {"$in": message_ids}})
        logger.info(f"Deleted {result.deleted_count} old chat messages.")

    # Delete old sessions
    # Exclude active session from deletion
    query = {
        "created_at": {"$lt": time_difference},
        "session_id": {"$ne": active_session_id} if active_session_id else {}
    }
    old_session_count = sessions_collection.count_documents(query)
    if old_session_count > 0:
        old_sessions = sessions_collection.find(query).limit(MAX_DELETE_LIMIT)
        session_ids = [session["session_id"] for session in old_sessions]
        
        # Delete sessions and their associated chat history
        sessions_collection.delete_many({"session_id": {"$in": session_ids}})
        chat_collection.delete_many({"session_id": {"$in": session_ids}})
        logger.info(f"Deleted {len(session_ids)} old sessions and their associated chat history.")

    # Update session creation time based on latest message
    if active_session_id:
        try:
            # Get the latest message timestamp for the active session
            latest_message = chat_collection.find_one(
                {"session_id": active_session_id},
                sort=[("timestamp", -1)]
            )
            if latest_message:
                # Update session creation time to match latest message
                sessions_collection.update_one(
                    {"session_id": active_session_id},
                    {"$set": {"created_at": latest_message["timestamp"]}}
                )
                logger.info(f"Updated creation time for session {active_session_id}")
        except Exception as e:
            logger.error(f"Error updating session creation time: {str(e)}")

    cpu_after = psutil.cpu_percent(interval=1)
    logger.info(f"CPU Usage Before Deletion: {cpu_before}%")
    logger.info(f"CPU Usage After Deletion: {cpu_after}%")

# Run Scheduler in a Background Thread
def run_scheduler():
    while True:
        schedule.run_pending()
        time.sleep(60)  


schedule.every(SCHEDULER_INTERVAL).minutes.do(delete_old_chats)

# Start scheduler in a separate thread
scheduler_thread = threading.Thread(target=run_scheduler, daemon=True)
scheduler_thread.start()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)

