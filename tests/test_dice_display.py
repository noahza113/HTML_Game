import unittest

import app as game


def roll_state(scene_id, page, roll=14, modifier=0, dc=11):
    total = roll + modifier
    return {
        "current_scene_id": scene_id,
        "page": page,
        "playerStatus": {"Health": 100, "Sanity": 100},
        "playerInv": {},
        "endings": {},
        "last_roll": {"roll": roll, "modifier": modifier, "total": total, "dc": dc, "passed": total >= dc},
    }


class DiceDisplayTests(unittest.TestCase):
    def setUp(self):
        game.app.config["TESTING"] = True
        self.client = game.app.test_client()

    def render(self, state):
        with self.client.session_transaction() as session:
            session["game_state"] = state
        response = self.client.get("/story")
        self.assertEqual(response.status_code, 200)
        return response.get_data(as_text=True)

    def test_result_scenes_come_from_playbook(self):
        self.assertEqual(game.DICE_RESULT_SCENES, {"a1_dwarf_win", "a1_dwarf_loss"})

    def test_dice_shown_on_first_page_of_result_scene(self):
        html = self.render(roll_state("a1_dwarf_win", 0, roll=14, modifier=2))
        self.assertIn('class="dice-roll success"', html)
        self.assertIn('data-roll="14"', html)
        self.assertIn("vs DC 11", html)

    def test_failed_roll_is_marked_failure(self):
        html = self.render(roll_state("a1_dwarf_loss", 0, roll=3))
        self.assertIn('class="dice-roll failure"', html)

    def test_dice_hidden_on_later_pages_and_other_scenes(self):
        self.assertNotIn('class="dice-roll', self.render(roll_state("a1_dwarf_win", 1)))
        self.assertNotIn('class="dice-roll', self.render(roll_state("a1p1", 0)))


if __name__ == "__main__":
    unittest.main()
