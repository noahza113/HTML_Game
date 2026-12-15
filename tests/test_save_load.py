import copy
import unittest

import app as game


def sample_state(**overrides):
    state = {
        "current_scene_id": "a1_old_man_hit",
        "page": 2,
        "playerStatus": {"Health": 95, "Sanity": 80},
        "playerInv": copy.deepcopy(game.PLAYBOOK["playerInv"]),
        "endings": copy.deepcopy(game.PLAYBOOK.get("endings", {})),
        "last_roll": None,
    }
    state.update(overrides)
    return state


class SaveLoadTests(unittest.TestCase):
    def setUp(self):
        game.app.config["TESTING"] = True
        self.client = game.app.test_client()

    def test_save_returns_current_state(self):
        with self.client.session_transaction() as session:
            session["game_state"] = sample_state()

        response = self.client.get("/api/save")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["version"], game.SAVE_VERSION)
        self.assertEqual(data["state"]["current_scene_id"], "a1_old_man_hit")
        self.assertEqual(data["state"]["page"], 2)
        self.assertEqual(data["summary"]["health"], 95)
        self.assertEqual(data["summary"]["sanity"], 80)
        self.assertTrue(data["summary"]["preview"])

    def test_save_without_game_fails(self):
        response = self.client.get("/api/save")
        self.assertEqual(response.status_code, 400)

    def test_save_then_load_round_trip(self):
        with self.client.session_transaction() as session:
            session["game_state"] = sample_state()
        saved = self.client.get("/api/save").get_json()

        # Progress further, then load the earlier save
        other = game.app.test_client()
        response = other.post(
            "/api/load", json={"version": saved["version"], "state": saved["state"]}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["redirect"], "/story")

        with other.session_transaction() as session:
            self.assertEqual(session["game_state"], saved["state"])

        story = other.get("/story")
        self.assertEqual(story.status_code, 200)

    def test_load_rejects_bad_saves(self):
        bad_states = {
            "unknown scene": sample_state(current_scene_id="nope"),
            "negative page": sample_state(page=-1),
            "page too large": sample_state(page=999),
            "missing sanity": sample_state(playerStatus={"Health": 100}),
            "string health": sample_state(playerStatus={"Health": "100", "Sanity": 100}),
            "negative item": sample_state(playerInv={"Sword": -1}),
            "bad roll": sample_state(last_roll={"roll": 5}),
            "not an object": "hello",
        }
        for name, state in bad_states.items():
            with self.subTest(name):
                response = self.client.post(
                    "/api/load", json={"version": game.SAVE_VERSION, "state": state}
                )
                self.assertEqual(response.status_code, 400)

    def test_load_rejects_wrong_version_and_non_json(self):
        response = self.client.post("/api/load", json={"version": 999, "state": sample_state()})
        self.assertEqual(response.status_code, 400)

        response = self.client.post("/api/load", data="not json")
        self.assertEqual(response.status_code, 400)

    def test_load_drops_unknown_fields(self):
        state = sample_state(cheat_mode=True)
        response = self.client.post(
            "/api/load", json={"version": game.SAVE_VERSION, "state": state}
        )
        self.assertEqual(response.status_code, 200)
        with self.client.session_transaction() as session:
            self.assertNotIn("cheat_mode", session["game_state"])

    def test_load_restores_inherited_background(self):
        # a2_stew_take has no background of its own; it inherits kitchen_day.png
        self.assertNotIn("background", game.PLAYBOOK["scenes"]["a2_stew_take"])
        with self.client.session_transaction() as session:
            session["game_state"] = sample_state(
                current_scene_id="a2_stew_take", page=0, current_background="kitchen_day.png"
            )
        saved = self.client.get("/api/save").get_json()
        self.assertEqual(saved["state"]["current_background"], "kitchen_day.png")

        other = game.app.test_client()
        other.post("/api/load", json={"version": saved["version"], "state": saved["state"]})
        story = other.get("/story")
        self.assertIn(b'data-background-image="/backgrounds/kitchen_day.png"', story.data)

    def test_load_falls_back_to_scene_background(self):
        scene_id = "a2_stew_extra"
        scene_background = game.PLAYBOOK["scenes"][scene_id]["background"]
        cases = {
            "older save without background": sample_state(current_scene_id=scene_id, page=0),
            "unknown background": sample_state(
                current_scene_id=scene_id, page=0, current_background="../app.py"
            ),
            "non-string background": sample_state(
                current_scene_id=scene_id, page=0, current_background=["kitchen_day.png"]
            ),
        }
        for name, state in cases.items():
            with self.subTest(name):
                response = self.client.post(
                    "/api/load", json={"version": game.SAVE_VERSION, "state": state}
                )
                self.assertEqual(response.status_code, 200)
                with self.client.session_transaction() as session:
                    self.assertEqual(
                        session["game_state"]["current_background"], scene_background
                    )

    def test_new_game_resets_progress(self):
        with self.client.session_transaction() as session:
            session["game_state"] = sample_state()

        response = self.client.get("/new_game")
        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as session:
            self.assertEqual(session["game_state"]["current_scene_id"], "a1p1")

    def test_pages_include_save_load_controls(self):
        index = self.client.get("/")
        self.assertIn(b'data-save-load="load"', index.data)
        self.assertIn(b"save_load.js", index.data)

        story = self.client.get("/story")
        self.assertIn(b'data-save-load="save"', story.data)
        self.assertIn(b'data-save-load="load"', story.data)


if __name__ == "__main__":
    unittest.main()
