# ChatGPT Assistants UI

A small local Flask UI for chatting with an OpenAI Assistants API assistant.

This is a cleaned open-source release of an older personal prototype. It stores local chat metadata in a JSON file and uses environment variables for all credentials.

## Features

- Create, rename, select, and delete local chats
- One OpenAI thread per local chat
- Markdown rendering and code highlighting in the browser
- Simple Flask backend and static frontend

## Requirements

- Python 3.10+
- An OpenAI API key
- An existing Assistants API assistant ID

Install dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Configuration

```bash
cp .env.example .env
```

Set:

- `OPENAI_API_KEY`
- `OPENAI_ASSISTANT_ID`
- `FLASK_SECRET_KEY`

The app creates `chat_data.json` locally. That file is ignored by git.

## Run

```bash
export OPENAI_API_KEY="..."
export OPENAI_ASSISTANT_ID="..."
export FLASK_SECRET_KEY="change-me"
python app.py
```

Open:

```text
http://127.0.0.1:5000
```

## Notes

- This is a local prototype, not a hosted multi-user chat product.
- Do not commit `.env` or `chat_data.json`.
- The old tunnel helper and hardcoded credentials were removed for the public release.

## License

MIT
