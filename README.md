# Heavensborough

A Flask-based, choice-driven story game. The story is stored in `story/playbook.json`; 
Flask serves the pages and tracks the player's scene and stats.

## Requirements

- Python 3
- Flask (listed in `requirements.txt`)

## Run the game

From the project folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 app.py
```

Open http://127.0.0.1:5000 in your browser. To stop the server, press Control+C in the terminal running it.

## Tests

Check the story file for missing scene fields and broken choice links:

```bash
python3 tests/validate_story.py
```

Run the Flask app tests:
```bash
python3 -m unittest discover -s tests -p "test_*.py" -v
```
## Editing the story

Edit `story/playbook.json`. Each scene has text, choices, and stat changes.

A choice's `next_id` should match the ID of another scene. Run the story validator after editing to catch missing fields or invalid scene links.