import unittest
from unittest.mock import patch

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
        # Exactly the success/failure scenes named by dice-roll choices,
        # so the test keeps up as dice fights are added to the story
        expected = set()
        for scene in game.PLAYBOOK["scenes"].values():
            for choice in scene.get("choices", []):
                dice_roll = choice.get("dice_roll")
                if dice_roll:
                    expected.update((dice_roll["success_scene"], dice_roll["failure_scene"]))

        self.assertEqual(game.DICE_RESULT_SCENES, expected)
        self.assertIn("a1_dwarf_win", game.DICE_RESULT_SCENES)
        self.assertNotIn("a1p1", game.DICE_RESULT_SCENES)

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

    def test_a3_dice_choices_reach_and_display_both_outcomes(self):
        checks = (
            ("a3_francesca_dante", "a3_francesca_success", "a3_francesca_fail"),
            ("a3_guildhall_slash", "a3_guildhall_slash_success", "a3_guildhall_slash_fail"),
            ("a3_guildhall_pierce", "a3_guildhall_pierce_success", "a3_guildhall_pierce_fail"),
            ("a3_guildhall_fire", "a3_guildhall_fire_success", "a3_guildhall_fire_fail"),
        )
        for source_scene, success_scene, failure_scene in checks:
            for passed, result_scene in ((True, success_scene), (False, failure_scene)):
                with self.subTest(source_scene=source_scene, passed=passed):
                    client = game.app.test_client()
                    state = roll_state(source_scene, 0)
                    with client.session_transaction() as session:
                        session["game_state"] = state

                    roll_result = {
                        "roll": 18 if passed else 2,
                        "modifier": 0,
                        "total": 18 if passed else 2,
                        "dc": 15,
                        "passed": passed,
                    }
                    with patch.object(game, "roll_d20", return_value=roll_result):
                        response = client.post(
                            "/choice",
                            data={"next_id": game.PLAYBOOK["scenes"][source_scene]["choices"][0]["next_id"]},
                        )
                    self.assertEqual(response.status_code, 302)

                    with client.session_transaction() as session:
                        self.assertEqual(
                            session["game_state"]["current_scene_id"],
                            result_scene,
                        )
                        self.assertEqual(session["game_state"]["last_roll"], roll_result)

                    response = client.get("/story")
                    html = response.get_data(as_text=True)
                    self.assertIn(
                        'class="dice-roll success"' if passed else 'class="dice-roll failure"',
                        html,
                    )


if __name__ == "__main__":
    unittest.main()
