# movie-trivia-ai
A Python command-line app that takes the watched movie list from your Letterboxd export and uses the Anthropic API to create a 10-question movie trivia quiz.

## Setup
1. `pip install -r requirements.txt`
2. Create a `.env` file with `ANTHROPIC_API_KEY=your-key`
3. Export your Letterboxd data and put `watched.csv` in this folder (it needs at least 10 films)
4. `python main.py`

## How it handles things going wrong
- **API failures:** timeouts, connection problems and server errors are retried up to 3 times, with a short wait between tries. A rejected API key stops the app with a clear message.
- **Broken AI replies:** if the quiz isn't valid JSON, or a question is missing fields, doesn't have 4 options or has an answer letter other than A to D, the app asks the model again (up to 3 times).
- **Missing setup:** clear messages if the API key or `watched.csv` is missing, or the list has fewer than 10 films.
- **Invalid answers:** only A, B, C or D is accepted (blank answers and things like "AB" are rejected).
- **Score tracking:** your running score shows after each question and your final score at the end.

## Tests
`python -m unittest test_main.py` runs the tests without an API key, using a fake client.
