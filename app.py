# Python Flask backend

import copy
import json
import os
import random
from flask import Flask, render_template, request, session, redirect, url_for, send_from_directory, jsonify, make_response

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

# Scenes reached by a dice roll: their first page shows the rolled d20
DICE_RESULT_SCENES = {
    scene_id
    for scene in PLAYBOOK.get("scenes", {}).values()
    for choice in scene.get("choices", [])
    if choice.get("dice_roll")
    for scene_id in (choice["dice_roll"].get("success_scene"), choice["dice_roll"].get("failure_scene"))
    if scene_id
}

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
    return send_from_directory(sounds_path, "heartbeatloop.mp3", mimetype="audio/mpeg",
    )


@app.route("/sounds/hurt")
def hurt_sound():
    sounds_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Sounds")
    return send_from_directory(sounds_path, "hurt_sound.mp3", mimetype="audio/mpeg")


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
    status_change = state.pop("last_status_change", None)
    session["game_state"] = state
    scenes = PLAYBOOK.get("scenes", {})

    # Handle page navigation
    if request.method == "POST" and request.form.get("page_back") == "page_back":
        state["page"] = max(0, state.get("page", 0) - 1)
        session["game_state"] = state
        return redirect(url_for("story"))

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
    dice_display = (
        state.get("last_roll")
        if scene_id in DICE_RESULT_SCENES and page == 0 and scene is not None
        else None
    )

    # Filter choices that require a specific inventory item > 0
    available_choices = []
    for choice in current_scene.get("choices", []):
        req_item = choice.get("required_item")
        if not req_item or state["playerInv"].get(req_item, 0) > 0:
            available_choices.append(choice)

    low_sanity = state["playerStatus"].get("Sanity", 100) < 75
    health = state["playerStatus"].get("Health", 100)
    sanity = state["playerStatus"].get("Sanity", 100)

    response = make_response(render_template(
        "story.html",
        scene=scene,
        is_terminal=scene_id == "end_demo",
        choices=available_choices if scene is None else [],
        health=health,
        sanity=sanity,
        state=state,
        status_change=status_change,
        background_url=(
            url_for("story_background", filename=state["current_background"])
            if state.get("current_background")
            else ""
        ),
        low_sanity=low_sanity,
        roll_result=roll_result,
        roll_outcome=roll_outcome,
        dice_roll=dice_display,
    ))
    # Never show a cached copy (e.g. via browser Back): it would offer choices
    # from a scene the player has already left.
    response.headers["Cache-Control"] = "no-store"
    return response


@app.route("/choice", methods=["POST"])
def choice():
    if "game_state" not in session:
        return redirect(url_for("index"))

    state = session["game_state"]
    scenes = PLAYBOOK.get("scenes", {})
    current_scene = scenes.get(state["current_scene_id"])

    if current_scene is None:
        return "Current scene not found", 500
    
    # The choices page sends the scene it was showing. If the player has moved
    # on since (double-click, browser Back, a second tab), the submission is
    # stale: show the scene they are really in instead of applying it.
    from_scene = request.form.get("scene_id")
    if from_scene is not None and from_scene != state["current_scene_id"]:
        return redirect(url_for("story"))

    next_id = request.form.get("next_id")
    eligible_choices = [
        choice for choice in current_scene.get("choices", [])
        if not choice.get("required_item") or state["playerInv"].get(choice["required_item"], 0) > 0
    ]
    selected = next((choice for choice in eligible_choices if choice.get("next_id") == next_id), None,)

    if selected is None:
        # Not a choice in this scene (e.g. a stale page): show the current scene
        return redirect(url_for("story"))

    if next_id not in scenes:
        return "Choice leads to a missing scene", 500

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
    health_change = next_scene.get("health_change", 0)
    sanity_change = next_scene.get("sanity_change", 0)
    state["playerStatus"]["Health"] += health_change
    state["playerStatus"]["Sanity"] += sanity_change
    state["last_status_change"] = (
        {"health": health_change, "sanity": sanity_change}
        if health_change or sanity_change
        else None
    )

    session["game_state"] = state
    return redirect(url_for("story"))


@app.route("/reset")
def reset():
    session.clear()
    return redirect(url_for("index"))


@app.route("/new_game")
def new_game():
    init_game_state()
    return redirect(url_for("story"))


# ---------- Save / Load ----------
# Saves live in the player's browser (localStorage). The server builds the
# snapshot and validates it on load, so an edited or outdated save can't
# put the game into a broken state.

SAVE_VERSION = 1
MAX_STAT = 1_000_000

# Backgrounds a save may restore: only images the playbook itself uses
KNOWN_BACKGROUNDS = {
    scene["background"]
    for scene in PLAYBOOK.get("scenes", {}).values()
    if scene.get("background")
}


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and abs(value) <= MAX_STAT


def _validate_int_dict(value, field, non_negative=False):
    if not isinstance(value, dict):
        raise ValueError(f"{field} must be an object")
    for key, count in value.items():
        if not isinstance(key, str) or not _is_int(count):
            raise ValueError(f"{field} has an invalid entry")
        if non_negative and count < 0:
            raise ValueError(f"{field} cannot contain negative values")
    return dict(value)


def validate_save_state(data):
    # Returns a clean game state built only from known, well-formed fields
    if not isinstance(data, dict):
        raise ValueError("Save data must be an object")

    scenes = PLAYBOOK.get("scenes", {})
    scene_id = data.get("current_scene_id")
    if not isinstance(scene_id, str) or scene_id not in scenes:
        raise ValueError("Save refers to an unknown scene")

    page = data.get("page", 0)
    # +1 allows for the roll-result line added to dwarf_win / dwarf_loss
    max_page = len(scenes[scene_id].get("text", [])) + 1
    if not _is_int(page) or not 0 <= page <= max_page:
        raise ValueError("Save has an invalid page")

    status = _validate_int_dict(data.get("playerStatus"), "playerStatus")
    if "Health" not in status or "Sanity" not in status:
        raise ValueError("playerStatus must include Health and Sanity")

    inventory = _validate_int_dict(data.get("playerInv"), "playerInv", non_negative=True)
    endings = _validate_int_dict(
        data.get("endings", copy.deepcopy(PLAYBOOK.get("endings", {}))), "endings"
    )

    last_roll = data.get("last_roll")
    if last_roll is not None:
        if (
            not isinstance(last_roll, dict)
            or not all(_is_int(last_roll.get(k)) for k in ("roll", "modifier", "total", "dc"))
            or not isinstance(last_roll.get("passed"), bool)
        ):
            raise ValueError("Save has an invalid dice roll")
        last_roll = {k: last_roll[k] for k in ("roll", "modifier", "total", "dc", "passed")}

    # Most scenes inherit the background of an earlier scene, so it must be saved.
    # Older saves (or ones naming an image no longer in the story) fall back to
    # the current scene's own background.
    background = data.get("current_background")
    if not isinstance(background, str) or background not in KNOWN_BACKGROUNDS:
        background = scenes[scene_id].get("background")

    return {
        "current_scene_id": scene_id,
        "current_background": background,
        "page": page,
        "playerStatus": status,
        "playerInv": inventory,
        "endings": endings,
        "last_roll": last_roll,
    }


def save_summary(state):
    # Short description shown on a save slot
    scene = PLAYBOOK.get("scenes", {}).get(state["current_scene_id"], {})
    text_lines = scene.get("text", [])
    preview = ""
    if text_lines:
        preview = text_lines[min(state.get("page", 0), len(text_lines) - 1)]
        if len(preview) > 90:
            preview = preview[:87].rstrip() + "..."
    return {
        "preview": preview,
        "health": state["playerStatus"].get("Health"),
        "sanity": state["playerStatus"].get("Sanity"),
    }


@app.route("/api/save", methods=["GET"])
def api_save():
    if "game_state" not in session:
        return jsonify({"error": "No game in progress"}), 400
    try:
        state = validate_save_state(session["game_state"])
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    return jsonify({"version": SAVE_VERSION, "state": state, "summary": save_summary(state)})


@app.route("/api/load", methods=["POST"])
def api_load():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or payload.get("version") != SAVE_VERSION:
        return jsonify({"error": "This save file is not compatible"}), 400
    try:
        state = validate_save_state(payload.get("state"))
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    session["game_state"] = state
    return jsonify({"ok": True, "redirect": url_for("story")})
        

if __name__ == "__main__":
    app.run(debug=True)
