# Read the Room 💗

**Read the Room** is a retro-inspired, browser-based sentiment analysis and mini-game project. It combines a sentiment analyzer with two AI-powered games that challenge players to understand how messages are perceived.

The interface features a playful pink background, bright accent colours, pixel-inspired headings, and desktop-window-style panels.

## Screenshots

### Play menu

Choose between the two game modes: **Guess the Vibe** and **Beat the AI**.

![Read the Room play menu](docs/images/play-menu.webp)

### Player profile

The guest profile displays the player's level, XP progress, games played, correct answers, accuracy, highest score, daily streak, and player-since date. Players can also change their display name.

![Guest player profile](docs/images/profile.png)

### Guess the Vibe

Play a 10-question game. Read each message and choose whether its intended sentiment is positive, neutral, or negative. After answering, compare your choice with the AI's prediction and confidence.

![Guess the Vibe game](docs/images/guess-the-vibe.webp)

### Beat the AI

Try to fool the sentiment model by writing five original sentences. For each sentence, choose the vibe you genuinely intend, submit it for analysis, and see whether the AI agrees or disagrees.

![Beat the AI game](docs/images/beat-the-ai.webp)

### Other pages

The project also includes a welcome page for creating a guest profile, a standalone sentiment analyzer, and an analysis history page. The original screenshots for these pages can be kept in `docs/images/` and referenced here as they are added.

## Features

### Guest player profiles

- Start with a player name; no email address or password is required.
- View level, XP, games played, correct answers, accuracy, highest score, daily streak, and profile creation date.
- Rename the guest profile.
- Guest progress is associated with the browser session/profile. Clearing browser cookies or using another browser or device may mean the profile is no longer recognised.

### Sentiment analyzer

- Submit text and view the model's predicted sentiment and confidence.
- Review previous analyses in the history page.

### Guess the Vibe

- Play a 10-question sentiment-reading game.
- Classify each message as **Positive**, **Neutral**, or **Negative**.
- Reveal the AI's prediction and confidence after answering.
- Review your results and compare your answers with the AI.
- Earn points and XP for correct answers and game completion.

### Beat the AI

- Play a five-sentence challenge.
- Write a sentence and select the vibe a person would genuinely read from it: **Positive**, **Neutral**, or **Negative**.
- The sentiment model analyzes each sentence and reveals its prediction, confidence, and probability breakdown.
- Outcomes are based on whether the AI's prediction differs from the player's stated intended vibe:
  - **Fooled:** the AI disagrees with the intended vibe with at least 60% confidence — 20 points.
  - **Confused:** the AI disagrees with less than 60% confidence — 10 points.
  - **Agreed:** the AI matches the intended vibe — 0 points.
- Earn XP from points, plus a completion reward.
- This mode has a daily XP cap of 120 XP. Matches can still be played after reaching the cap, but no additional XP is awarded for the day.
- Each sentence can only be used once per player. Inputs are validated, and scoring is handled server-side.
- Beat the AI uses separate stats and does not change the accuracy or high score from Guess the Vibe.

**Note:** The intended vibe in Beat the AI is self-reported by the player. The game measures whether the model agrees with that stated intention; it cannot independently verify what a person truly intended.

## Tech stack

- Python
- Django
- SQLite
- Hugging Face Transformers
- PyTorch
- HTML, CSS, and JavaScript

## Run locally

### 1. Clone the repository

```bash
git clone https://github.com/sejalmankarr/read-the-room.git
cd read-the-room
```

If you have already cloned the repository, open its folder in VS Code. The folder should contain `manage.py`.

### 2. Create and activate a virtual environment (Windows)

```cmd
python -m venv venv
venv\Scripts\activate.bat
```

On macOS or Linux, use:

```bash
python -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Configure environment variables

If the project uses a `.env` file, create it in the same folder as `manage.py` and add your own local development settings:

```env
DJANGO_SECRET_KEY=replace-this-with-your-own-secret-key
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost
```

Do not publish your real secret key or commit your `.env` file to GitHub.

### 5. Apply database migrations

```bash
python manage.py migrate
```

### 6. (Optional) Warm up the sentiment model

If the project provides the `warmup_model` management command, run it once to download/load the model before playing:

```bash
python manage.py warmup_model
```

### 7. Start the development server

```bash
python manage.py runserver
```

Open this address in your browser:

<http://127.0.0.1:8000/>

To stop the server, return to the terminal and press `Ctrl + C`.

## Run the tests

```bash
python manage.py test
```

The project test suite includes coverage for guest profiles, sentiment analysis, Guess the Vibe, and Beat the AI.

## Project structure

```text
read-the-room/
├── analyzer/          # Sentiment analyzer and analysis history
├── config/            # Django project settings and URL configuration
├── game/              # Guess the Vibe and Beat the AI game logic
├── players/           # Guest player profiles and player-related logic
├── docs/
│   └── images/        # README screenshots
├── static/
│   ├── css/           # Retro styling
│   └── js/            # Front-end JavaScript
├── templates/         # Shared HTML templates
├── manage.py          # Django management command
├── requirements.txt   # Python dependencies
└── README.md
```

## Notes

- This is a Django development setup. Django's `runserver` command is intended for local development, not production hosting.
- The local SQLite database (`db.sqlite3`) is created when migrations are applied.
- Keep `.env`, local database files containing personal progress, and other private files out of public commits unless you intentionally want to share them.
- The AI's sentiment prediction is a model output and may not match how every person interprets a message.

## Author

Created by **Sejal Mankar**.

---

If you find a problem or have an idea for an improvement, feel free to open an issue or contribute through a pull request.
