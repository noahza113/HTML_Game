# Python Flask backend

import copy
import json
import os
import random
from flask import Flask, render_template, request, session, redirect, url_for, send_from_directory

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
page = 0

def init_game_state():
    # Initializes a fresh player session from playbook defaults
    session["game_state"] = {
        "current_scene_id": "a1p1",
        "current_background": PLAYBOOK.get("scenes", {}).get("a1p1", {}).get("background"),
        "playerStatus": copy.deepcopy(PLAYBOOK.get("playerStatus", {"Health": 100, "Sanity": 100})),
        "playerInv": copy.deepcopy(PLAYBOOK.get("PlayerInv", {})),
        "playerStatus": copy.deepcopy(PLAYBOOK.get("playerStatus", {"Health": 100, "Mana": 200, "Sanity": 100})),
        "playerInv": copy.deepcopy(PLAYBOOK.get("playerInv", {})),
        "endings": copy.deepcopy(PLAYBOOK.get("endings", {})),
        "last_roll": None
    }


def roll_d20(modifier=0, dc=10):
    # Simulates a D&D d20 skill check
    roll = random.randint(1, 20)
    total = roll + modifier
    return {"roll": roll, "modifier": modifier, "total": total, "dc": dc, "passed": total >= dc}


@app.route("/")
def index():
    if "game_state" not in session:
        init_game_state()

    return render_template("index.html")


@app.route("/sounds/dice-roll")
def dice_roll_sound():
    sounds_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Sounds")
    return send_from_directory(
        sounds_path,
        "shake-and-roll-dice-soundbible.mp3",
        mimetype="audio/mpeg",
    )


@app.route("/sounds/sanity-loss")
def sanity_loss_sound():
    sounds_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Sounds")
    return send_from_directory(
        sounds_path,
        "heartbeatloop.mp3",
        mimetype="audio/mpeg",
    )


@app.route("/sounds/background-music")
def background_music():
    sounds_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Sounds")
    return send_from_directory(
        sounds_path,
        "Come Play with Me.mp3",
        mimetype="audio/mpeg",
    )


@app.route("/backgrounds/<path:filename>")
def story_background(filename):
    backgrounds_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backgrounds")
    return send_from_directory(backgrounds_path, filename)


@app.route("/story", methods=["GET", "POST"])
def story():
    if "game_state" not in session:
        init_game_state()

    state = session["game_state"]
    scenes = PLAYBOOK.get("scenes", {})

    if request.method == "POST" and request.form.get("page_next") == "page_next":
        state["page"] = state.get("page", 0) + 1
        session["game_state"] = state
        return redirect(url_for("story"))

    scene_id = state.get("current_scene_id", "a1p1")
    current_scene = scenes.get(scene_id)
    if current_scene is None:
        return "Current scene not found", 500

    if not state.get("current_background") and current_scene.get("background"):
        state["current_background"] = current_scene["background"]
        session["game_state"] = state

# Handle roll results for speific scenes
    roll_result = (
        state.get("last_roll")
        if scene_id in ("dwarf_win", "dwarf_loss")
        else None
    )
    roll_outcome = None
    if roll_result:
        rolle_outcome = "SUCCESS" if scene_id == "dwarf_win" else "KNOCKED OUT"

    text_lines = current_scene.get("text", [])
    if scene_id in ("dwarf_win", "dwarf_loss") and state.get("last_roll"):
        roll_result = state["last_roll"]
        outcome = "You win the fight." if roll_result["passed"] else "You lose the fight."
        text_lines = [
            f"You rolled {roll_result['total']} on the d20. {outcome}",
            *text_lines,
        ]
    page = state.get("page", 0)
    scene = text_lines[page] if page < len(text_lines) else None

    # Filter choices that require a specific inventory item > 0
    available_choices = []
    for choice in current_scene.get("choices", []):
        req_item = choice.get("required_item")
        if not req_item or state["playerInv"].get(req_item, 0) > 0:
            choice_for_template = dict(choice)
            dice_roll = choice.get("dice_roll")
            possible_scenes = (
                [dice_roll.get("success_scene"), dice_roll.get("failure_scene")]
                if dice_roll
                else [choice.get("next_id")]
            )
            choice_for_template["sanity_loss"] = bool(possible_scenes) and all(
                scenes.get(possible_scene, {}).get("sanity_change", 0) < 0
                for possible_scene in possible_scenes
            )
            available_choices.append(choice_for_template)

    low_sanity = state["playerStatus"].get("Sanity", 100) < 75
    health = state["playerStatus"].get("Health", 100)
    sanity = state["playerStatus"].get("Sanity", 100)

    return render_template(
        "story.html",
        scene=scene,
        is_terminal=scene_id == "end_demo",
        choices=available_choices if scene is None else [],
        health=health,
        sanity=sanity,
        state=state,
        background_url=(
            url_for("story_background", filename=state["current_background"])
            if state.get("current_background")
            else ""
        ),
        low_sanity=low_sanity,
        roll_result=roll_result,
        roll_outcome=roll_outcome
    )


@app.route("/choice", methods=["POST"])
def choice():
    if "game_state" not in session:
        return redirect(url_for("index"))

    state = session["game_state"]
    scenes = PLAYBOOK.get("scenes", {})
    current_scene = scenes.get(state["current_scene_id"])

    if current_scene is None:
        return "Current scene not found", 500
    
    next_id = request.form.get("next_id")
    eligible_choices = [
        choice for choice in current_scene.get("choices", [])
        if not choice.get("required_item") or state["playerInv"].get(choice["required_item"], 0) > 0
    ]
    selected = next((choice for choice in eligible_choices if choice.get("next_id") == next_id), None,)

    if selected is None or next_id not in scenes:
        return "Invalid choice", 400

    dice_roll = selected.get("dice_roll")
    if dice_roll:
        success_scene = dice_roll.get("success_scene")
        failure_scene = dice_roll.get("failure_scene")
        if success_scene not in scenes or failure_scene not in scenes:
            return "Invalid dice roll configuration", 500

        roll_result = roll_d20(
            modifier=dice_roll.get("modifier", 0),
            dc=dice_roll.get("dc", 10),
        )
        state["last_roll"] = roll_result
        next_id = success_scene if roll_result["passed"] else failure_scene

    state["last_roll"] = state.get("last_roll") if next_id not in ("dwarf_win", "dwarf_loss") else state["last_roll"]
    next_scene = scenes[next_id]
    if not state.get("current_background"):
        state["current_background"] = current_scene.get("background")
    if next_scene.get("background"):
        state["current_background"] = next_scene["background"]
    state["current_scene_id"] = next_id
    state["page"] = 0
    state["playerStatus"]["Health"] += next_scene.get("health_change", 0)
    state["playerStatus"]["Sanity"] += next_scene.get("sanity_change", 0)

    session["game_state"] = state
    return redirect(url_for("story"))


@app.route("/reset")
def reset():
    session.clear()
    return redirect(url_for("index"))
        

if __name__ == "__main__":
    app.run(debug=True)
