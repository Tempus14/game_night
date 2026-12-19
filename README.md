# Game Night Scoreboard

A Streamlit app for running a team-based game show evening.

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Run

```powershell
streamlit run app.py
```

The app stores its state in `data/state.json` and writes timestamped backups to
`data/backups/` after saves. If `data/state.json` is ever damaged, the app offers
to restore the latest readable backup and keeps the damaged file as a copy.

The `data` folder is always the one in this project, no matter where the app is
started from. Set the environment variable `GAME_NIGHT_DATA_DIR` to use another
folder.

Several browser windows can be open at once, for example a laptop for input and
a large screen that shows the scoreboard. The scoreboard refreshes by itself.

## Test

```powershell
pytest
```

## Theme

Change app colors in `.streamlit/config.toml`. The custom CSS in
`game_night/views/styles.css` uses
Streamlit's own theme variables, including the basic color palette, so it
follows the configured Streamlit theme.

Use `game_night/theme.py` only for default team colors. The rest is managed in the `.streamlit/config.toml`.

## Add a Game Type

Each view has its own module in `game_night/views/`. To add a game with the mode
`quiz`:

1. Create `game_night/views/quiz_game.py` with a render function. Start from
   `simple_game.py` and save with `save_game_result`.
2. Start the key of every input widget with `quiz_`, and add `quiz` to
   `GAME_MODES` in `drafts.py`, so that inputs survive switching views.
3. Add a `quiz_game` page to `PAGES` in `game_night/views/__init__.py`.
4. Add the texts to `game_night/i18n.py` in both languages, including
   `nav.quiz_game` and `history.mode.quiz`.

## Current Features

- Configure teams at the start of the evening.
- Show a large-screen-friendly overall scoreboard.
- Add direct-ranking game results.
- Allow competition-ranking ties, such as `1, 2, 2, 4`.
- Award game-night points using `num_teams - rank`.
- Keep automatic JSON saves and backups.
- Support multi-round games.
- Support rank, score point and penalty point input.
- Switch the user interface between English and German.
