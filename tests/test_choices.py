import copy
import unittest

import app as game


class ChoiceTests(unittest.TestCase):
    def test_every_choice_transitions_to_its_target(self):
        game.app.config["TESTING"] = True

        for scene_id, scene in game.PLAYBOOK["scenes"].items():
            for choice in scene.get("choices", []):
                with self.subTest(scene=scene_id, choice=choice["label"]):
                    client = game.app.test_client()
                    inventory = copy.deepcopy(game.PLAYBOOK.get("playerInv", {}))

                    required_item = choice.get("required_item")
                    if required_item:
                        inventory[required_item] = max(1, inventory.get(required_item, 0))

                    with client.session_transaction() as session:
                        session["game_state"] = {
                            "current_scene_id": scene_id,
                            "playerStatus": copy.deepcopy(game.PLAYBOOK["playerStatus"]),
                            "playerInv": inventory,
                            "endings": copy.deepcopy(game.PLAYBOOK.get("endings", {})),
                            "last_roll": None,
                        }

                    response = client.post(
                        "/choice",
                        data={"next_id": choice["next_id"]},
                    )
                    self.assertEqual(response.status_code, 302)

                    with client.session_transaction() as session:
                        actual_scene = session["game_state"]["current_scene_id"]

                    if choice["next_id"] == "dwarf_roll":
                        self.assertIn(actual_scene, {"dwarf_win", "dwarf_loss"})
                    else:
                        self.assertEqual(actual_scene, choice["next_id"])


if __name__ == "__main__":
    unittest.main()