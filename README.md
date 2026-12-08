# Read the Room 💗

**Read the Room** is a retro-inspired, browser-based sentiment analysis project. It lets visitors enter a player name, submit text to see the detected sentiment and confidence, and revisit previous analyses through a history page.

The interface uses a playful pink background, bright accent colours, pixel-inspired headings, and desktop-window-style panels.

## Screenshots

### Welcome page

Visitors can choose a player name and start without creating an account or entering an email address.

![Read the Room welcome page](docs/images/welcome.webp)

### Player profile

The guest profile displays the player's level, XP progress, games played, correct answers, accuracy, highest score, daily streak, and player-since date. It also provides a way to change the player name.

![Guest player profile](docs/images/profile.png)

### Sentiment analyzer

Enter text and select **Read the vibe** to view the sentiment result and the model's confidence score.

![Sentiment analyzer and result](docs/images/analyzer.png)

### Analysis history

The history page displays recent analyses, including the submitted text, sentiment label, confidence, and date/time.

![Analysis history](docs/images/history.webp)

## Features

- **Guest player profiles:** start with a player name; no email or password is required.
- **Sentiment analysis:** submit text and view the predicted sentiment and confidence.
- **Analysis history:** review recent analyses (up to the latest 50 shown on the page).
- **Player stats:** view level, XP, and profile statistics.
- **Rename profile:** change the guest player name from the profile page.
- **Retro interface:** responsive, colourful styling with a nostalgic desktop-window look.

> Guest progress is associated with the browser. Clearing browser cookies or using a different browser/device may mean the guest profile is not recognised there.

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

### 2. Install the dependencies

```bash
python -m pip install -r requirements.txt
```

### 3. Configure environment variables

Create a `.env` file in the same folder as `manage.py`. Add your own Django secret key and local development settings:

```env
DJANGO_SECRET_KEY=replace-this-with-your-own-secret-key
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost
```

Do not publish your real secret key or commit your `.env` file to GitHub.

### 4. Apply database migrations

```bash
python manage.py migrate
```

This creates the local SQLite database tables, including the guest-player tables.

### 5. Start the development server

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

## Project structure

```text
read-the-room/
├── analyzer/        # Sentiment analysis app
├── config/          # Django project settings and URL configuration
├── players/         # Guest player profiles and player-related logic
├── static/
│   ├── css/         # Retro styling
│   └── js/          # Front-end JavaScript
├── templates/       # Shared HTML templates
├── manage.py        # Django management command
├── requirements.txt # Python dependencies
└── README.md
```

## Notes

- This is a Django development setup. The `runserver` command is intended for local development, not production hosting.
- The local database file (`db.sqlite3`) is created when migrations are applied.
- Keep `.env`, database files containing local data, and other private files out of public commits unless you intentionally want to share them.

## Author

Created by **Sejal Mankar**.

---

If you find a problem or have an idea for an improvement, feel free to open an issue or contribute through a pull request.
