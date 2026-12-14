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
