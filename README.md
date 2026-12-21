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
- Play Name the Map Point live in the app, on a map without names.
- Continue a live game after reloading the page.
- Switch the user interface between English and German.

## Interrupted Games

The games that are played live in the app are saved after every step, in
`data/running/`. After reloading the page or restarting the app, the setup of
the game offers to continue or discard the interrupted game, and the menu
marks it as running. After continuing, the timer restarts for the current turn.

Only one interrupted game is kept for each of the three live games. If it is
continued in another window, the first window shows a warning and can no longer
save the progress or the result. Files loaded in the setup and results that are
being entered are lost on a reload.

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

The running game is kept while switching views and when the page is reloaded,
see [Interrupted games](#interrupted-games).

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

## Name the Map Point

In German the game is called "Kartenpunkte benennen". The map shows numbered
points without their names, and the teams in turn name them. A wrong answer or
no answer in time puts the team out. The last team still in wins the round.
Each round has one of two modes:

- **Pick and name**: the team picks a point and names it. The host clicks
  the point on the map, then **Reveal name**, and then **Right** or
  **Wrong**. Until the name is revealed, a misclick can be fixed by clicking
  another point. After a wrong answer the point stays revealed, so nobody can
  name it any more.
- **Name any place**: the team names any place that is still hidden. The host
  types it in. Case and accents do not matter, and umlauts can be written as
  `ae`, `oe`, `ue`, for example `Koeln`. If the place is one of the points,
  its point is revealed. If not, it is looked up online. If it lies close to
  a hidden point, for example `Cologne` for `Köln`, that point is revealed
  and the host decides with **Right** or **Wrong**, as in the other mode.
  Otherwise it is drawn as a red cross where it really is, and the host puts
  the team out with **Out**. The host can also click the point that was
  named, reveal its name and decide.

The round ends when one team is left, when all points are revealed, or when
the host ends it. Team order, timer, taking back the last step and points work as
in Name One More. While a revealed name waits for **Right** or **Wrong**, it
cannot be taken back. Taking back a decided answer hides its point again.

Each round uses a list of places, loaded from a file. After loading, the app
only shows the file name and the number of places. A line has the name,
latitude and longitude, or only the name:

```text
Cities;Latitude;Longitude
Hamburg;53.55;9.99
Köln;50,94;6,96
München
```

The columns are separated by semicolons or tabs, as in Higher / Lower. A file
with commas only is read too, if its positions use decimal points, as English
spreadsheets save them. A first line like `Cities;Latitude;Longitude`, or a
single word like `Capitals` in a file of names, is a header: it becomes the
category of the round. Places without a position are
looked up online when the file is loaded. The setup then offers the list with
all positions as a download, so that nothing needs to be looked up next time.
**Show the map with all names** lets the host check the places before the
game; do not turn it on while the screen is shared.

The points are numbered from north to south. A name only reaches the browser
once it is revealed.

While playing, the map is as high as the window, and the points and names grow
with it. On a shared screen, close the sidebar and use the browser's full
screen mode (F11) to make the map even larger.

### Internet connection

The map background comes from [CARTO](https://carto.com/basemaps), and places
are looked up with [Nominatim](https://nominatim.org/) of OpenStreetMap. Both
need an internet connection, and only this game uses them. Places that are
typed in are sent to OpenStreetMap. Without a connection the game shows a
warning and still works: the points are drawn without a map, and the host
decides with the buttons. Places without a position cannot be loaded then.
After a failed connection the app does not try again for 30 seconds, so that
nothing waits for it, unless the host clicks **Check connection again**.
The rules are in `game_night/map_points.py` and the online services in
`game_night/geo.py`.

