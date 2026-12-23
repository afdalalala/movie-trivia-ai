import os
import sys
import time
import json

import pandas as pd
import anthropic
from dotenv import load_dotenv


MOVIE_FILE = "watched.csv"
SAMPLE_SIZE = 10
MAX_API_TRIES = 3      # how many times to call the API before giving up
MAX_QUIZ_TRIES = 3     # how many times to ask again if the quiz comes back broken
VALID_ANSWERS = ["A", "B", "C", "D"]

PROMPT = """
                                        You are the 'Cinematic Vault Master,' a witty and deeply knowledgeable film historian. 
                                        Your goal is to create a high-stakes, 10-question trivia challenge based on the 10 movies provided as a JSON.
                                        STRICT JSON STRUCTURE:
                                        {
                                        "quiz_title": "String",
                                        "questions": [
                                            {
                                            "id": 1,
                                            "category": "String",
                                            "question": "String",
                                            "options": ["Option A", "Option B", "Option C", "Option D"],
                                            "correct_letter": "A", 
                                            "bonus_fact": "String"
                                            }
                                        ]
                                        }

                                        RULES:
                                        1. The 'options' array must contain exactly 4 strings. DO NOT include "A)" or "B)" inside these strings.
                                        2. The 'correct_letter' must be exactly one uppercase character: "A", "B", "C", or "D".
                                        3. Return ONLY raw JSON. No markdown backticks, no intro, no outro.

                                        ### YOUR CONSTRAINTS:
                                        1. VARIETY: Mix up the questions. Include:
                                        - 3 "Plot Twists" (Specific narrative details).
                                        - 3 "Behind the Lens" (Director style, cinematography, or production mishaps).
                                        - 2 "Cast & Crew" (Unexpected roles or voice acting).
                                        - 2 "The Academy & Beyond" (Awards, box office, or cultural impact).

                                        2. DIFFICULTY CURVE: Start easy and make questions progressively harder. 
                                        Question 10 should be "The Final Boss" level (only a true cinephile would know it).

                                        3. ENGAGEMENT: For every answer, provide a "Bonus Fact" that gives extra context 
                                        (e.g., "Did you know this scene was actually improvised?").

                                        4. FORMATTING: Use clean Markdown. 
                                        - Questions 1-10 first.
                                        - A clear horizontal line separator.
                                        - Answers and Bonus Facts at the bottom, clearly labeled.

                                        5. TONE: Be encouraging but slightly snobbish about great cinema—think "Letterboxd Top 250" energy.

                                        You prioritize FACTUAL RIGIDITY over creative prose. 

                                        ### THE VERIFICATION FIREWALL (Execute these steps before writing any question):
                                        1. SOURCE CHECK: Use ONLY confirmed facts from the provided movie list. 
                                        2. CAMEO VERIFICATION: If a question involves a 'Cameo' or 'Uncredited Role', you must cross-reference your internal weights. If there is a <100percent certainty (e.g., Taylor Swift in Bullet Train), DISCARD the question and pick a different movie.
                                        3. ADAPTATION CHECK: If referencing a specific version of a story (e.g., Death Note 2015 Drama vs. Manga), you must verify the specific ending of THAT version.
                                        4. CALCULATION CHECK: For box office figures, use 'Approximately' and ensure the 'Correct Answer' is the widely accepted industry total (Box Office Mojo/The Numbers)."""


def make_client():
    """Load the API key from .env and stop with a clear message if it's missing."""
    load_dotenv()
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        sys.exit("No API key found. Add ANTHROPIC_API_KEY=your-key to a .env file in this folder.")
    return anthropic.Anthropic(api_key=key)


def pick_movies(path=MOVIE_FILE):
    """Read the Letterboxd export and return 10 random films as 'Name(Year), ...'."""
    if not os.path.exists(path):
        sys.exit(f"Can't find {path}. Export your Letterboxd data and put watched.csv in this folder.")

    watched_file = pd.read_csv(path)
    if "Name" not in watched_file.columns or "Year" not in watched_file.columns:
        sys.exit(f"{path} needs 'Name' and 'Year' columns, like the Letterboxd export.")
    if len(watched_file) < SAMPLE_SIZE:
        sys.exit(f"You need at least {SAMPLE_SIZE} films in {path}, but it only has {len(watched_file)}.")

    selected_movies = watched_file.sample(SAMPLE_SIZE)
    movies_string = ""
    for name, year in zip(selected_movies["Name"], selected_movies["Year"]):
        movies_string = movies_string + str(name) + "(" + str(year) + "), "
    return movies_string


def ask_claude(client, movies_string):
    """Call the API, retrying a few times if the call fails. Returns the reply text."""
    for attempt in range(1, MAX_API_TRIES + 1):
        try:
            message = client.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=3000,
                temperature=0.1,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": PROMPT,
                                "cache_control": {"type": "ephemeral"}
                            },
                            {
                                "type": "text",
                                "text": f"Here are my movies: {movies_string}"
                            }
                        ]
                    }
                ]
            )
            return message.content[0].text
        except anthropic.AuthenticationError:
            # A wrong key won't fix itself, so there's no point retrying
            sys.exit("Your API key was rejected. Check ANTHROPIC_API_KEY in your .env file.")
        except anthropic.APIError as error:
            # Timeouts, no internet, rate limits and server errors all land here
            print(f"The API call failed (try {attempt} of {MAX_API_TRIES}): {error}")
            if attempt < MAX_API_TRIES:
                wait = 2 * attempt
                print(f"Trying again in {wait} seconds...")
                time.sleep(wait)

    sys.exit("Couldn't reach the API. Check your internet connection and try again later.")


def clean_reply(raw_text):
    """Strip ```json fences in case the model adds them anyway."""
    cleaned_json = raw_text.strip()
    if cleaned_json.startswith("```"):
        cleaned_json = cleaned_json.split("```")[1]
    if cleaned_json.startswith("json"):
        cleaned_json = cleaned_json[4:]
    return cleaned_json.strip()


def parse_quiz(text):
    """Turn the reply into a dict, or raise ValueError if it isn't a valid quiz."""
    quiz = json.loads(text)  # json.JSONDecodeError is a kind of ValueError

    questions = quiz.get("questions") if isinstance(quiz, dict) else None
    if not isinstance(questions, list) or len(questions) == 0:
        raise ValueError("the quiz has no list of questions")

    for qs in questions:
        for field in ["id", "category", "question", "options", "correct_letter", "bonus_fact"]:
            if field not in qs:
                raise ValueError(f"a question is missing '{field}'")
        if not isinstance(qs["options"], list) or len(qs["options"]) != 4:
            raise ValueError(f"question {qs['id']} doesn't have exactly 4 options")
        if qs["correct_letter"] not in VALID_ANSWERS:
            raise ValueError(f"question {qs['id']} has an invalid answer letter")

    return quiz


def generate_trivia(client, movies_string):
    """Get a valid quiz, asking the model again if the reply is broken."""
    for attempt in range(1, MAX_QUIZ_TRIES + 1):
        raw_text = ask_claude(client, movies_string)
        try:
            return parse_quiz(clean_reply(raw_text))
        except ValueError as error:
            print(f"The AI sent back a broken quiz ({error}). Asking again... ({attempt} of {MAX_QUIZ_TRIES})")

    sys.exit("The AI kept sending broken quizzes. Please try again later.")


def get_answer():
    """Keep asking until the player types exactly A, B, C or D."""
    user_ans = input("Enter your answer (A,B,C,D): ").strip().upper()
    while user_ans not in VALID_ANSWERS:
        print("Your answer must be A,B,C or D only!")
        user_ans = input("Enter your answer (A,B,C,D): ").strip().upper()
    return user_ans


def play_trivia(trivia):
    """Ask each question, keep score, and return the final score."""
    score = 0
    total = len(trivia["questions"])

    print("--- MOVIE TRIVIA ---")
    print()

    for qs in trivia["questions"]:
        print("QUESTION" + " " + str(qs["id"]) + " "+ " | " + str(qs["category"]))
        print("-------------------------")
        print(str(qs["question"]))
        print("-------------------------")
        print()

        count=0
        ans_options="ABCD"
        for option in qs["options"]:
            print(ans_options[count] + ". " +str(option))
            count+=1
        print("-" * 50)
        print()

        user_ans = get_answer()

        if user_ans == qs["correct_letter"]:
            score += 1
            print("The answer is correct!")
        else:
            print("The answer is incorrect!")
            print("The correct answer is "+ str(qs["correct_letter"]))
        print(f"Score: {score}/{total}")
        print("-" * 50)

        print("Bonus Fact: " + str(qs["bonus_fact"]))
        print("-" * 50)
        print()

    print(f"FINAL SCORE: {score}/{total}")
    return score


if __name__ == "__main__":
    client = make_client()
    movies_string = pick_movies()
    trivia_questions = generate_trivia(client, movies_string)
    play_trivia(trivia_questions)
