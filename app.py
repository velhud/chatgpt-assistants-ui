import os
import sys
import time
import json
import uuid
import webbrowser
from flask import Flask, render_template, request, jsonify, session

from openai import OpenAI

########################################################################
# 1. CONFIG & GLOBALS
########################################################################

API_KEY = os.getenv("OPENAI_API_KEY")
ASSISTANT_ID = os.getenv("OPENAI_ASSISTANT_ID")
FLASK_SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "dev-only-change-me")
DATA_FILE_NAME = os.getenv("CHAT_DATA_FILE", "chat_data.json")

if not API_KEY:
    raise RuntimeError("OPENAI_API_KEY is required.")
if not ASSISTANT_ID:
    raise RuntimeError("OPENAI_ASSISTANT_ID is required.")


def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

app = Flask(__name__,
            static_folder=resource_path('static'),
            template_folder=resource_path('templates'))

app.secret_key = FLASK_SECRET_KEY

client = OpenAI(api_key=API_KEY)

# The file where we'll keep a permanent record of all chats & messages
DATA_FILE = resource_path(DATA_FILE_NAME)

# We'll store all chat data in memory in this dict (loaded at startup).
# Structure:
# app_data = {
#   "chats": {
#       <chatId>: {
#         "name": <string>,
#         "thread_id": <string from OpenAI>,
#         "messages": [ { "role": <>, "content": <> }, ... ]
#       }, ...
#   }
# }
app_data = {"chats": {}}

########################################################################
# 2. STARTUP: LOAD & SAVE
########################################################################

def load_data():
    """Load chat data from DATA_FILE into app_data. Creates empty file if needed."""
    global app_data
    if not os.path.exists(DATA_FILE):
        # Create an empty structure
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump({"chats": {}}, f, indent=2)
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            app_data = data
    except Exception as e:
        print(f"Error loading {DATA_FILE}: {e}")
        # fallback to empty
        app_data = {"chats": {}}

def save_data():
    """Write current app_data to DATA_FILE."""
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(app_data, f, indent=2)
    except Exception as e:
        print(f"Error saving data to {DATA_FILE}: {e}")

def init_app_data():
    """Load existing data from JSON file at startup."""
    load_data()
    
    # Verify each chat has a valid thread_id
    for chat_id in list(app_data["chats"].keys()):
        chat = app_data["chats"][chat_id]
        try:
            # Try to retrieve the thread to verify it exists
            client.beta.threads.retrieve(chat["thread_id"])
        except Exception as e:
            print(f"Error verifying thread {chat['thread_id']} for chat {chat_id}: {e}")
            # Create a new thread if the old one is invalid
            try:
                new_thread = client.beta.threads.create()
                chat["thread_id"] = new_thread.id
                # Clear messages since we have a new thread
                chat["messages"] = []
                save_data()
            except Exception as create_error:
                print(f"Error creating new thread for chat {chat_id}: {create_error}")
                # Remove invalid chat
                del app_data["chats"][chat_id]
                save_data()

########################################################################
# 3. HELPER FUNCTIONS
########################################################################

def content_to_text(content):
    """
    Convert various content formats to plain text.
    Handles both old string format and new array format from the Assistants API.
    """
    if isinstance(content, str):
        return content
    elif isinstance(content, list):
        text_parts = []
        for item in content:
            if isinstance(item, dict):
                if item.get("type") == "text":
                    text_value = item.get("text", {})
                    if isinstance(text_value, dict):
                        text_parts.append(text_value.get("value", ""))
                    else:
                        text_parts.append(str(text_value))
        return " ".join(text_parts).strip()
    return str(content)

def poll_run_until_finished(thread_id, run_id):
    """
    Poll the run until it finishes or fails. Return final status.
    """
    while True:
        current_run = client.beta.threads.runs.retrieve(thread_id=thread_id, run_id=run_id)
        if current_run.status in ["completed", "failed", "cancelled", "incomplete", "expired"]:
            return current_run.status
        time.sleep(1.0)

def get_chat_or_404(chat_id):
    """
    Utility to retrieve a chat from our in-memory app_data by ID,
    or return None if not found.
    """
    return app_data["chats"].get(chat_id)

########################################################################
# 4. FLASK ROUTES
########################################################################

# Call the init_app_data() function directly during the script initialization
init_app_data()

@app.before_request
def ensure_active_chat_in_session():
    """
    Make sure session has an 'active_chat_id' field (could be None).
    """
    if "active_chat_id" not in session:
        session["active_chat_id"] = None


@app.route("/")
def index():
    return render_template("index.html")


# ------------------- Chat Management Endpoints ------------------- #

@app.route("/create_chat", methods=["POST"])
def create_chat():
    """
    1) Create a new OpenAI Thread
    2) Store in our local data with a unique local chat_id
    3) Set that chat as active
    """
    try:
        # Create new thread for this specific chat
        new_thread = client.beta.threads.create()
        chat_id = uuid.uuid4().hex[:8]
        
        # Store the new chat with its unique thread
        app_data["chats"][chat_id] = {
            "name": "New Chat",
            "thread_id": new_thread.id,
            "messages": []
        }
        save_data()

        session["active_chat_id"] = chat_id
        return jsonify({"chatId": chat_id, "name": "New Chat"})
    except Exception as e:
        print(f"Error creating chat: {e}")
        return jsonify({"error": "Failed to create chat"}), 500


@app.route("/list_chats", methods=["GET"])
def list_chats():
    """
    Returns all existing chats plus the current active one.
    """
    all_chats = []
    for cid, cinfo in app_data["chats"].items():
        all_chats.append({
            "chatId": cid,
            "name": cinfo["name"]
        })

    return jsonify({
        "chats": all_chats,
        "activeChatId": session["active_chat_id"]
    })


@app.route("/set_active_chat", methods=["POST"])
def set_active_chat():
    """
    Switch the user's active chat to the given chatId.
    """
    data = request.get_json()
    chat_id = data.get("chatId")
    if chat_id in app_data["chats"]:
        session["active_chat_id"] = chat_id
        return jsonify({"status": "ok"})
    return jsonify({"status": "error", "message": "Chat not found"}), 400


@app.route("/delete_chat", methods=["POST"])
def delete_chat():
    """
    Delete the local chat record. If it's the active chat, clear it.
    """
    data = request.get_json()
    chat_id = data.get("chatId")
    if chat_id in app_data["chats"]:
        del app_data["chats"][chat_id]
        save_data()
        if session["active_chat_id"] == chat_id:
            session["active_chat_id"] = None
        return jsonify({"status": "ok"})
    else:
        return jsonify({"status": "error", "message": "Chat not found"}), 400


@app.route("/rename_chat", methods=["POST"])
def rename_chat():
    """
    Rename the local chat record and save.
    """
    data = request.get_json()
    chat_id = data.get("chatId")
    new_name = data.get("newName", "").strip()
    chat = get_chat_or_404(chat_id)
    if not chat:
        return jsonify({"status": "error", "message": "Chat not found"}), 400

    chat["name"] = new_name if new_name else "New Chat"
    save_data()
    return jsonify({"status": "ok"})


@app.route("/clear_chat", methods=["POST"])
def clear_chat():
    """
    1) Creates a new Thread on OpenAI
    2) Replaces the old thread_id with the new one
    3) Empties local messages for that chat
    """
    data = request.get_json()
    chat_id = data.get("chatId")
    chat = get_chat_or_404(chat_id)
    if not chat:
        return jsonify({"status": "error", "message": "No valid chat selected."}), 400

    new_thread = client.beta.threads.create()
    chat["thread_id"] = new_thread.id
    chat["messages"] = []
    save_data()

    return jsonify({"status": "ok"})


# ------------------- Conversation Endpoints ------------------- #
@app.route("/get_messages", methods=["POST"])
def get_messages():
    """
    Returns all messages we have stored in local data for the chat.
    """
    data = request.get_json()
    chat_id = data.get("chatId")
    chat = get_chat_or_404(chat_id)
    if not chat:
        return jsonify({"messages": []})

    try:
        # Verify thread exists and get messages
        thread_id = chat["thread_id"]
        client.beta.threads.retrieve(thread_id)  # This will raise an error if thread doesn't exist
        
        return jsonify({"messages": chat["messages"]})
    except Exception as e:
        print(f"Error retrieving messages for chat {chat_id}: {e}")
        return jsonify({"messages": []})

@app.route("/send_message", methods=["POST"])
def send_message():
    data = request.get_json()
    user_input = data.get("message", "").strip()
    chat_id = data.get("chatId", None)

    if not user_input:
        return jsonify({"assistant_message": "Please enter a valid message."})
    if not chat_id:
        return jsonify({"assistant_message": "No active chat selected."})

    chat = get_chat_or_404(chat_id)
    if not chat:
        return jsonify({"assistant_message": "Chat not found."})

    try:
        # 1) Add user message to local data
        chat["messages"].append({
            "role": "user",
            "content": user_input
        })
        save_data()

        # 2) Send user message to the Thread in OpenAI
        thread_id = chat["thread_id"]
        
        # Create user message in the Thread
        client.beta.threads.messages.create(
            thread_id=thread_id,
            role="user",
            content=user_input
        )

        # 3) Create a run to get assistant's reply
        run = client.beta.threads.runs.create(
            thread_id=thread_id,
            assistant_id=ASSISTANT_ID
        )
        
        # 4) Wait for completion
        final_status = poll_run_until_finished(thread_id, run.id)

        # 5) If completed, find the last assistant message from the Thread
        if final_status == "completed":
            # Get messages from thread
            messages_response = client.beta.threads.messages.list(thread_id=thread_id)
            
            assistant_text = None
            
            # Look for the most recent assistant message
            for msg in messages_response.data:
                if msg.role == "assistant":
                    if hasattr(msg, 'content') and msg.content:
                        for content_block in msg.content:
                            if content_block.type == "text":
                                assistant_text = content_block.text.value
                                break
                    break

            if assistant_text is None:
                assistant_text = "No response generated."

            # Add assistant message to local data
            chat["messages"].append({
                "role": "assistant",
                "content": assistant_text
            })
            save_data()

            return jsonify({"assistant_message": assistant_text})
        else:
            error_msg = f"Run ended with status: {final_status}"
            chat["messages"].append({
                "role": "assistant",
                "content": error_msg
            })
            save_data()
            return jsonify({"assistant_message": error_msg})

    except Exception as e:
        print(f"Error in send_message: {str(e)}")
        error_msg = f"An error occurred: {str(e)}"
        return jsonify({"assistant_message": error_msg})

########################################################################
# 5. LAUNCH
########################################################################

def open_browser():
    webbrowser.open_new("http://127.0.0.1:3000/")

if __name__ == "__main__":
    # Load data once at startup
    init_app_data()

    # Run the app
    app.run(debug=False, host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "5000")))
