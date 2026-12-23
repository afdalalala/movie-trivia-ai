"""Tests that run without an API key. The Anthropic client is replaced by a fake.

Run with:  python -m unittest test_main.py
"""
import json
import unittest
from unittest import mock

import httpx
import anthropic

import main


def good_quiz():
    question = {
        "id": 1,
        "category": "Plot Twists",
        "question": "Who is Keyser Soze?",
        "options": ["Verbal", "Keaton", "Kujan", "Hockney"],
        "correct_letter": "A",
        "bonus_fact": "Fun fact.",
    }
    return {"quiz_title": "Test", "questions": [question, dict(question, id=2, correct_letter="B")]}


def fake_reply(text):
    """Looks like what client.messages.create returns."""
    return mock.Mock(content=[mock.Mock(text=text)])


def connection_error():
    return anthropic.APIConnectionError(request=httpx.Request("POST", "https://api.anthropic.com"))


class ParseQuizTests(unittest.TestCase):
    def test_good_quiz_passes(self):
        self.assertEqual(main.parse_quiz(json.dumps(good_quiz())), good_quiz())

    def test_not_json_fails(self):
        with self.assertRaises(ValueError):
            main.parse_quiz("Here is your quiz!")

    def test_wrong_number_of_options_fails(self):
        quiz = good_quiz()
        quiz["questions"][0]["options"] = ["only", "three", "options"]
        with self.assertRaises(ValueError):
            main.parse_quiz(json.dumps(quiz))

    def test_bad_answer_letter_fails(self):
        quiz = good_quiz()
        quiz["questions"][0]["correct_letter"] = "E"
        with self.assertRaises(ValueError):
            main.parse_quiz(json.dumps(quiz))

    def test_fences_are_stripped(self):
        self.assertEqual(main.clean_reply('```json\n{"a": 1}\n```'), '{"a": 1}')


class RetryTests(unittest.TestCase):
    @mock.patch("main.time.sleep")
    def test_api_failure_is_retried(self, _sleep):
        client = mock.Mock()
        client.messages.create.side_effect = [connection_error(), fake_reply("ok")]
        self.assertEqual(main.ask_claude(client, "Heat(1995), "), "ok")
        self.assertEqual(client.messages.create.call_count, 2)

    @mock.patch("main.time.sleep")
    def test_gives_up_after_max_tries(self, _sleep):
        client = mock.Mock()
        client.messages.create.side_effect = connection_error()
        with self.assertRaises(SystemExit):
            main.ask_claude(client, "Heat(1995), ")
        self.assertEqual(client.messages.create.call_count, main.MAX_API_TRIES)

    def test_broken_quiz_is_asked_again(self):
        client = mock.Mock()
        client.messages.create.side_effect = [fake_reply("not json"), fake_reply(json.dumps(good_quiz()))]
        self.assertEqual(main.generate_trivia(client, "Heat(1995), "), good_quiz())
        self.assertEqual(client.messages.create.call_count, 2)


class PlayTests(unittest.TestCase):
    @mock.patch("builtins.input", side_effect=["", "AB", "a", "c"])
    def test_blank_and_double_answers_are_rejected(self, fake_input):
        # "" and "AB" are refused, "a" is accepted for Q1 (correct), "c" for Q2 (wrong)
        with mock.patch("builtins.print"):
            score = main.play_trivia(good_quiz())
        self.assertEqual(score, 1)
        self.assertEqual(fake_input.call_count, 4)


class SetupTests(unittest.TestCase):
    def test_missing_csv_exits(self):
        with self.assertRaises(SystemExit):
            main.pick_movies("no_such_file.csv")

    @mock.patch("main.load_dotenv")
    @mock.patch.dict("os.environ", {}, clear=True)
    def test_missing_api_key_exits(self, _load):
        with self.assertRaises(SystemExit):
            main.make_client()


if __name__ == "__main__":
    unittest.main()
