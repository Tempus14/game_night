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
   Buttons and file uploaders must not use this prefix, because their state
   cannot be set again.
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
- Support the cutting game.
- Play Higher / Lower live in the app, with one word list per round.
- Play Name One More live in the app, a sudden-death game with a turn timer.
- Switch the user interface between English and German.

## Higher / Lower

In German the game is called "Größer / Kleiner". Each round uses one word list,
loaded from a file so that no value appears on the shared screen. After loading,
the app only shows the file name and the number of words.

A word list has two columns, the word and its value, for example:

```text
Mountains;m
Mount Everest;8849
K2;8611
```

The columns are separated by semicolons or tabs. Commas are not accepted,
because they can be decimal separators: save CSV files with semicolons (as Excel
does with German settings), or save as tab-separated text. A header row is
skipped. A value may use a
point or a comma as decimal separator (`1234.5` or `1234,5`), but no thousands
separators. Without a category name, the round is named after the header of
the word column (`Mountains` above), or else after the file. Without a unit,
the header of the value column is used (`m` above). The words are shuffled
when the game starts.

The first word is shown with its value. Each team in turn guesses whether the
next word has a higher or a lower value than the word before. Equal values count
as correct. A wrong guess eliminates the team. Teams are ranked by the order in
which they were eliminated, and the last team still in wins the round. If the
words run out first, the teams still in share the first place.

By default the teams play in leaderboard order, with the leader first, because
playing later is an advantage. They can be shuffled for every round instead.
Each round gives evening-style points (`num_teams - rank`), and the sum decides
the game. A value is only sent to the browser once it is revealed.

The running game is kept while switching views, but not when the page is
reloaded.

## Name One More

In German the game is called "Einer geht noch". The host names a category, for
example rivers in Europe, and the teams in turn name one more thing that fits
it. A team that repeats an answer, names something wrong or runs out of time is
out. The last team still in wins the round. The category can be entered in the
setup or when the round starts.

Each turn takes one click: **Valid** or **Out**. A misclick can be taken back.
Each round can have a timer, which starts again for every turn. It runs in the
browser and only shows when the time is up: the host still decides.

A round can also use each first letter only once (A-Z and Ä, Ö, Ü). The host
then clicks the first letter of a valid answer instead of **Valid**, and the
letter cannot be clicked again in this round.

By default the last-placed team goes first, because going first is an
advantage: more answers are left. The teams can be shuffled for every round
instead. The host can end a round early, for example when the category is used
up. The teams still in then share the first place. Points are awarded as in
Higher / Lower.

The rules are in `game_night/sudden_death.py`, so that other sudden-death games
can use them.
