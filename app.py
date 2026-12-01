# Python Flask backend

import copy
import json
import os
import random
from flask import Flask, render_template, request, session, redirect, url_for

app = Flask(__name__)
app.secret_key = "heavensborough_secret_key"

PLAYBOOK_PATH = os.path.join("story", "playbook.json")

def load_playbook():
    # Loads playbook.json safely from the story folder
    try:
        with open(PLAYBOOK_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        print(f"Error loading {PLAYBOOK_PATH}: {e}")
        return {"playerStatus": {}, "PlayerInv": {}, "endings": {}, "scenes": {}}

PLAYBOOK = load_playbook()
