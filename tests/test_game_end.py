import copy
import unittest
from unittest.mock import patch

import app as game


def make_state(scene_id, page=0, health=None, endings=None):
    status = copy.deepcopy(game.PLAYBOOK["playerStatus"])
    if health is not None:
        status["Health"] = health
    return {
        "current_scene_id": scene_id,
        "page": page,
        "playerStatus": status,
        "playerInv": copy.deepcopy(game.PLAYBOOK["playerInv"]),
        "endings": endings if endings is not None else {},
        "last_roll": None,
    }


def choice_into_ending():
    # A (scene, choice) pair whose choice leads straight to an ending
    for scene_id, scene in game.PLAYBOOK["scenes"].items():
        for choice in scene.get("choices", []):
            if not choice.get("dice_roll") and choice["next_id"] in game.ENDING_SCENES:
                return scene_id, choice["next_id"]
    raise AssertionError("No choice leads to an ending")


class GameEndTests(unittest.TestCase):
    def setUp(self):
        game.app.config["TESTING"] = True
        self.client = game.app.test_client()

    def set_state(self, state):
        with self.client.session_transaction() as session:
            session["game_state"] = state

    def get_state(self):
        with self.client.session_transaction() as session:
            return session["game_state"]

    def story_html(self):
        response = self.client.get("/story")
        self.addCleanup(response.close)
        self.assertEqual(response.status_code, 200)
        return response.get_data(as_text=True)

    def test_endings_come_from_story(self):
        self.assertTrue(game.ENDING_SCENES)
        for ending_id in game.ENDING_SCENES:
            self.assertEqual(game.PLAYBOOK["scenes"][ending_id]["choices"], [])

    def test_last_page_of_ending_offers_play_again(self):
        ending_id = game.ENDING_SCENES[0]
        last_page = len(game.PLAYBOOK["scenes"][ending_id]["text"]) - 1
        self.set_state(make_state(ending_id, page=last_page, endings={ending_id: 1}))

        html = self.story_html()
        self.assertIn('id="play-again-button"', html)
        self.assertNotIn('id="next-button"', html)
        self.assertIn(f"Endings found: 1 of {len(game.ENDING_SCENES)}", html)

    def test_ending_never_pages_into_blank_screen(self):
        ending_id = game.ENDING_SCENES[0]
        self.set_state(make_state(ending_id, page=0))
        self.client.post("/story", data={"page_next": "page_next"})

        html = self.story_html()
        self.assertIn('id="story-text"', html)
        self.assertIn('id="play-again-button"', html)

    def test_reaching_an_ending_is_counted_and_kept(self):
        scene_id, ending_id = choice_into_ending()
        self.set_state(make_state(scene_id, page=99))
        self.client.post("/choice", data={"scene_id": scene_id, "next_id": ending_id})
        self.assertEqual(self.get_state()["endings"][ending_id], 1)

        # Play again keeps the endings found
        self.client.get("/new_game")
        state = self.get_state()
        self.assertEqual(state["current_scene_id"], "a1p1")
        self.assertEqual(state["endings"][ending_id], 1)

        # So does returning to the title screen
        self.client.get("/reset")
        self.assertEqual(self.get_state()["endings"][ending_id], 1)

    def test_health_never_drops_below_zero(self):
        self.set_state(make_state("a3_guildhall_slash", page=99, health=10))
        failed_roll = {"roll": 1, "modifier": 0, "total": 1, "dc": 13, "passed": False}
        with patch.object(game, "roll_d20", return_value=failed_roll):
            self.client.post(
                "/choice",
                data={"scene_id": "a3_guildhall_slash", "next_id": "a3_guildhall_roll"},
            )

        state = self.get_state()
        self.assertEqual(state["current_scene_id"], "a3_guildhall_slash_fail")
        self.assertEqual(state["playerStatus"]["Health"], 0)
        self.assertEqual(state["last_status_change"]["health"], -10)

    def test_no_health_means_game_over(self):
        scene_id = "a3_guildhall_slash_fail"
        last_page = len(game.PLAYBOOK["scenes"][scene_id]["text"]) - 1
        self.set_state(make_state(scene_id, page=last_page, health=0))

        html = self.story_html()
        self.assertIn("Game over", html)
        self.assertIn('id="play-again-button"', html)
        self.assertNotIn("choice_button", html)

        # Choices are refused even if submitted directly
        next_id = game.PLAYBOOK["scenes"][scene_id]["choices"][0]["next_id"]
        response = self.client.post("/choice", data={"scene_id": scene_id, "next_id": next_id})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.get_state()["current_scene_id"], scene_id)

    def test_reset_link_asks_for_confirmation(self):
        self.set_state(make_state("a1p1"))
        self.assertIn("return confirm(", self.story_html())

    def test_loading_older_save_keeps_endings_found_since(self):
        first, second = game.ENDING_SCENES[0], game.ENDING_SCENES[1]
        self.set_state(make_state("a1p1", endings={first: 1}))
        saved = self.client.get("/api/save").get_json()

        # Later the player finds another ending, then loads the older save
        self.set_state(make_state("a1p1", endings={first: 1, second: 2}))
        response = self.client.post(
            "/api/load", json={"version": saved["version"], "state": saved["state"]}
        )
        self.assertEqual(response.status_code, 200)
        endings = self.get_state()["endings"]
        self.assertEqual(endings[first], 1)
        self.assertEqual(endings[second], 2)

    def test_load_drops_old_ending_names(self):
        ending_id = game.ENDING_SCENES[0]
        state = make_state("a1p1", endings={"Ending1": 0, "Ending6": 0, ending_id: 2})
        response = self.client.post("/api/load", json={"version": game.SAVE_VERSION, "state": state})
        self.assertEqual(response.status_code, 200)
        endings = self.get_state()["endings"]
        self.assertEqual(set(endings), set(game.ENDING_SCENES))
        self.assertEqual(endings[ending_id], 2)


if __name__ == "__main__":
    unittest.main()
