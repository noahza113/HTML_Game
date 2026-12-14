import copy
import unittest

import app as game


class ChoiceTests(unittest.TestCase):
    def test_story_background_persists_when_next_scene_has_no_background(self):
        client = game.app.test_client()
        with client.session_transaction() as session:
            session["game_state"] = {
                "current_scene_id": "a1p1",
                "page": 0,
                "playerStatus": copy.deepcopy(game.PLAYBOOK["playerStatus"]),
                "playerInv": copy.deepcopy(game.PLAYBOOK["playerInv"]),
                "last_roll": None,
            }

        response = client.get("/story")
        self.addCleanup(response.close)
        self.assertIn(b'data-background-image="/backgrounds/guildhall.jpeg"', response.data)

        response = client.post("/choice", data={"next_id": "a1_old_man"})
        self.addCleanup(response.close)
        self.assertEqual(response.status_code, 302)

        with client.session_transaction() as session:
            self.assertEqual(
                session["game_state"]["current_background"],
                "guildhall.jpeg",
            )

        response = client.get("/backgrounds/guildhall.jpeg")
        self.addCleanup(response.close)
        self.assertEqual(response.status_code, 200)

    def test_story_background_updates_when_scene_sets_a_new_background(self):
        client = game.app.test_client()
        next_scene = game.PLAYBOOK["scenes"]["a1_nightshade_road"]
        with client.session_transaction() as session:
            session["game_state"] = {
                "current_scene_id": "a1_quest_one",
                "current_background": "guildhall.jpeg",
                "page": 0,
                "playerStatus": copy.deepcopy(game.PLAYBOOK["playerStatus"]),
                "playerInv": copy.deepcopy(game.PLAYBOOK["playerInv"]),
                "last_roll": None,
            }

        response = client.post(
            "/choice",
            data={"next_id": "a1_nightshade_road"},
        )
        self.addCleanup(response.close)
        self.assertEqual(response.status_code, 302)

        with client.session_transaction() as session:
            self.assertEqual(
                session["game_state"]["current_background"],
                next_scene["background"],
            )

    def test_dice_roll_choice_has_audio_marker(self):
        client = game.app.test_client()
        with client.session_transaction() as session:
            session["game_state"] = {
                "current_scene_id": "a1_dwarf_fight",
                "page": 4,
                "playerStatus": copy.deepcopy(game.PLAYBOOK["playerStatus"]),
                "playerInv": copy.deepcopy(game.PLAYBOOK["playerInv"]),
                "last_roll": None,
            }

        response = client.get("/story")
        self.addCleanup(response.close)

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"data-dice-roll", response.data)

    def test_dice_roll_sound_is_served(self):
        response = game.app.test_client().get("/sounds/dice-roll")
        self.addCleanup(response.close)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "audio/mpeg")

    def test_hurt_sound_is_served(self):
        response = game.app.test_client().get("/sounds/hurt")
        self.addCleanup(response.close)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "audio/mpeg")

    def test_stat_decrease_is_shown_once_after_scene_change(self):
        client = game.app.test_client()
        with client.session_transaction() as session:
            session["game_state"] = {
                "current_scene_id": "a1_old_man",
                "page": 0,
                "playerStatus": copy.deepcopy(game.PLAYBOOK["playerStatus"]),
                "playerInv": copy.deepcopy(game.PLAYBOOK["playerInv"]),
                "last_roll": None,
            }

        response = client.post("/choice", data={"next_id": "a1_old_man_hit"})
        self.assertEqual(response.status_code, 302)

        response = client.get("/story")
        self.addCleanup(response.close)
        self.assertIn(b'data-previous="100">95</span>', response.data)
        self.assertIn(b'class="stat-delta stat-decreased" aria-hidden="true">-5</span>', response.data)
        self.assertIn(b'id="hurt-sound-audio"', response.data)

        with client.session_transaction() as session:
            self.assertNotIn("last_status_change", session["game_state"])

        response = client.get("/story")
        self.addCleanup(response.close)
        self.assertNotIn(b'class="stat-delta stat-decreased"', response.data)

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

                    if choice.get("dice_roll"):
                        dice_roll = choice["dice_roll"]
                        self.assertIn(
                            actual_scene,
                            {dice_roll["success_scene"], dice_roll["failure_scene"]},
                        )
                    else:
                        self.assertEqual(actual_scene, choice["next_id"])


if __name__ == "__main__":
    unittest.main()