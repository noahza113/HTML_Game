# Script to parse and validate a story from a text file
import json
from pathlib import Path

# Path to the playbook JSON file
PLAYBOOK = Path(__file__).resolve().parent.parent / "story" / "playbook.json"


def main():
    with PLAYBOOK.open(encoding="utf-8") as file:
        playbook = json.load(file) # Read the playbook JSON file

    scenes = playbook.get("scenes", {})
    errors = []

    # Validate each scene in the playbook
    for scene_id, scene in scenes.items():
        for field in ("text", "choices", "health_change", "sanity_change"):
            if field not in scene:
                errors.append(f"{scene_id}: missing '{field}'")

        for choice in scene.get("choices", []):
            label = choice.get("label")
            target = choice.get("next_id")
            if target not in scenes:
                errors.append(
                    f"{scene_id}: choice {label!r} "
                    f"points to missing scene {target!r}"
                )

            # A dice roll sends the player to its success or failure scene
            # instead of next_id, so both of those must exist too
            dice_roll = choice.get("dice_roll")
            if dice_roll is not None:
                for outcome in ("success_scene", "failure_scene"):
                    dice_target = dice_roll.get(outcome)
                    if dice_target not in scenes:
                        errors.append(
                            f"{scene_id}: choice {label!r} dice roll {outcome} "
                            f"points to missing scene {dice_target!r}"
                        )

    if errors:
        print("Story validation failed:")
        for error in errors:
            print(f"- {error}")
        raise SystemExit(1)

    print(f"Story validation passed ({len(scenes)} scenes).")


if __name__ == "__main__":
    main()
