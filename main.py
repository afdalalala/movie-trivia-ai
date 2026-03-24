import os
import pandas as pd
from dotenv import load_dotenv
from anthropic import Anthropic
import random
import json


def generate_trivia():  
    
    load_dotenv()
    key = os.getenv("ANTHROPIC_API_KEY") 
    client = Anthropic(api_key=key)

    movies_string = ""
    watched_file = pd.read_csv("watched.csv")
    sample_size = 10
    selected_movies = watched_file.sample(sample_size)

    movie_names = selected_movies["Name"].to_list()
    movie_years = selected_movies["Year"].to_list()

    for count in range(10):
        movies_string = movies_string + str(movie_names[count]) + "(" + str(movie_years[count]) + "), "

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
                            "text": """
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
                                        4. CALCULATION CHECK: For box office figures, use 'Approximately' and ensure the 'Correct Answer' is the widely accepted industry total (Box Office Mojo/The Numbers).""",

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
    
    print("--- MOVIE TRIVIA ---")
    print()

    raw_text = message.content[0].text.strip()

    if raw_text.startswith("```"):
        cleaned_json = raw_text.split("```")[1]
    else:
        cleaned_json = raw_text

    if cleaned_json.startswith("json"):
        cleaned_json = cleaned_json[4:].strip()
    
    return cleaned_json

def play_trivia(trivia):
    trivia = json.loads(trivia)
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

        user_ans = input("Enter your answer (A,B,C,D): ").upper()

        while user_ans not in "ABCD":
            print("Your answer must be A,B,C or D only!")
            user_ans = input("Enter your answer (A,B,C,D): ").upper()

        if user_ans == qs["correct_letter"]:
            print("The answer is correct!")
            print("-" * 50)
        else:
            print("The answer is incorrect!")
            print("The correct answer is "+ str(qs["correct_letter"]))
            print("-" * 50)
        
        print("Bonus Fact: " + str(qs["bonus_fact"]))
        print("-" * 50)
        print()



        

trivia_questions = generate_trivia()
play_trivia(trivia_questions)
