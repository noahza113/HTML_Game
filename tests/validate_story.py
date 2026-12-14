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
            target = choice.get("next_id")
            if target not in scenes:
                errors.append(
                    f"{scene_id}: choice {choice.get('label')!r} "
                    f"points to missing scene {target!r}"
                )

    if errors:
        print("Story validation failed:")
        for error in errors:
            print(f"- {error}")
        raise SystemExit(1)

    print(f"Story validation passed ({len(scenes)} scenes).")


if __name__ == "__main__":
    main()
