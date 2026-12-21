from __future__ import annotations


DEFAULT_LOCALE = "en"
LOCALES = ("de", "en")


TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {
        "app.title": "Game Night Scoreboard",
        "app.short_title": "Game Night",
        "nav.language": "Language",
        "nav.section.overview": "Overview",
        "nav.section.results": "Enter results",
        "nav.section.play": "Play",
        "nav.menu.simple_game": "Simple game",
        "nav.menu.multi_round_game": "Multi-round game",
        "nav.menu.cutting_game": "Cutting game",
        "nav.menu.higher_lower_game": "Higher / Lower",
        "nav.menu.name_one_more_game": "Name One More",
        "nav.menu.map_points_game": "Name the Map Point",
        "nav.menu.history": "Game history",
        "nav.interrupted": "{name} (running)",
        "nav.scoreboard": "Scoreboard",
        "nav.teams": "Teams",
        "nav.simple_game": "Add Simple Game",
        "nav.multi_round_game": "Add Multi-Round Game",
        "nav.cutting_game": "Add Cutting Game",
        "nav.higher_lower_game": "Add Higher / Lower Game",
        "nav.name_one_more_game": "Add Name One More Game",
        "nav.map_points_game": "Add Name the Map Point Game",
        "nav.history": "Game History",
        "scoreboard.empty": "Add teams before the first game.",
        "scoreboard.current_leader": "Current leader",
        "scoreboard.current_leaders": "Current leaders",
        "scoreboard.leader_points": "{points} points",
        "scoreboard.row_meta": "{wins} wins · {played} played",
        "scoreboard.compact_title": "Evening Scoreboard",
        "scoreboard.rank": "Rank",
        "scoreboard.name": "Name",
        "scoreboard.points": "Points",
        "teams.saved_warning": (
            "Games have already been saved. Team setup should normally stay "
            "fixed after the evening starts."
        ),
        "teams.name": "Team name",
        "teams.color": "Team color",
        "teams.add": "Add team",
        "teams.configured": "Configured teams",
        "teams.none": "No teams yet.",
        "teams.color_collapsed": "Color",
        "teams.remove": "Remove",
        "teams.reset_title": "Session Reset",
        "teams.reset_caption": (
            "Use this if you want to clear saved results or start the evening "
            "from scratch."
        ),
        "teams.reset_button": "Reset Game Night Session",
        "teams.name_empty": "Team name cannot be empty.",
        "teams.name_unique": "Team names must be unique.",
        "game.need_two_teams": (
            "Add at least two teams before saving game results."
        ),
        "game.input_mode": "Input mode",
        "game.input_points": "Point Mode",
        "game.input_rank": "Rank Mode",
        "game.point_scoring": "Point scoring",
        "game.score_points": "Score Points",
        "game.penalty_points": "Penalty Points",
        "game.penalty_caption": (
            "Lower penalty points rank higher."
        ),
        "game.score_caption": (
            "Higher score points rank higher."
        ),
        "game.tie_pattern_caption": (
            "Ties are allowed with skipped places, for example 1, 2, 2, 4."
        ),
        "game.name": "Game name",
        "game.save_result": "Save result",
        "game.rounds": "Rounds",
        "game.current_round": "Current round",
        "game.round_label": "Round {number}",
        "game.round_inputs": "Round inputs",
        "game.final_ranking_caption": (
            "Use this if the game directly produces a ranking and input only this ranking."
        ),
        "game.end_and_save": "End Game and Save Result",
        "game.name_empty": "Game name cannot be empty.",
        "game.missing_points": (
            "Points are missing for: {teams}. Enter 0 for a team without "
            "points."
        ),
        "game.missing_round_points": (
            "Points are missing in round {number} for: {teams}. Enter 0 for a "
            "team without points."
        ),
        "game.no_points": (
            "Enter the points of at least one round before saving."
        ),
        "game.teams_changed": (
            "The teams were changed in another window. Check the inputs and "
            "save again."
        ),
        "game.already_saved": (
            "The result of this game has already been saved, probably in "
            "another window. You can abandon the game here, the saved result "
            "is kept."
        ),
        "game.continued_elsewhere": (
            "This game was continued in another window, so its result is not "
            "saved here. Finish it there, or reload this page to continue it "
            "here with the progress from the other window."
        ),
        "running.title": "Interrupted game",
        "running.found": (
            "{name}: round {number} of {count}, last saved: {time}."
        ),
        "running.other_window": (
            "If the game is still open in another window, continue it in only "
            "one of them."
        ),
        "running.continue": "Continue",
        "running.discard": "Discard",
        "running.taken_over": (
            "This game was continued or ended in another window. If it is "
            "still running, continue playing only there. What you do here is "
            "no longer saved."
        ),
        "running.unreadable": (
            "The app cannot check at the moment whether a game is still "
            "running. Try again in a moment."
        ),
        "running.save_failed": (
            "The progress of this game cannot be saved at the moment. You can "
            "go on playing, but do not reload the page."
        ),
        "game.invalid_ranking_input": "Invalid ranking input.",
        "game.invalid_round_input": "Invalid round input.",
        "game.invalid_point_scoring_input": "Invalid point scoring input.",
        "cutting.default_name": "Cutting Challenge",
        "cutting.objects_rounds": "Objects / rounds",
        "cutting.live_performance": "Live Cutting Performance",
        "cutting.game_totals": "Game totals",
        "cutting.object": "Object",
        "cutting.object_default": "Object {number}",
        "cutting.part_a_weight": "Part A weight",
        "cutting.part_b_weight": "Part B weight",
        "cutting.round_heading": "Round {number}: {object_name}",
        "cutting.round_winner_points": "{points} round-winner points",
        "cutting.balance_label": "Cut balance",
        "cutting.points_short": "pts",
        "cutting.invalid_weights": "Round {number} has invalid weight data.",
        "cutting.missing_weights": (
            "Round {number} is incomplete for: {teams}. Enter both part "
            "weights, each greater than 0."
        ),
        "cutting.no_weights": (
            "Enter the weights of at least one round before saving."
        ),
        "hl.default_name": "Higher / Lower",
        "hl.setup_caption": (
            "Load each word list from a file, so that no value appears on the "
            "shared screen. The words are shuffled when the game starts, and "
            "each value is only shown once it is revealed."
        ),
        "hl.team_order": "Team order",
        "hl.order_leaderboard": "By leaderboard",
        "hl.order_random": "Random",
        "hl.order_leaderboard_caption": (
            "The leading team goes first and the last-placed team goes last. "
            "Going later is an advantage. The order is the same in every "
            "round."
        ),
        "hl.order_random_caption": (
            "The order is drawn again at the start of every round."
        ),
        "hl.sets": "Rounds (one word list each)",
        "hl.set_name": "Category",
        "hl.unit": "Unit",
        "hl.unit_placeholder": "for example m, $, years",
        "hl.file": "Word list (CSV or text file)",
        "hl.file_caption": (
            "Two columns: the word and its value, separated by a semicolon or "
            "a tab. A header row is skipped. Use a point or a comma as decimal "
            "separator, without thousands separators."
        ),
        "hl.file_loaded": "{file}: {count} words loaded.",
        "hl.header_skipped": "Skipped header: {header}",
        "hl.teams_changed": (
            "The teams were changed after this game started. Removed teams "
            "are left out when saving. Added teams do not play and are ranked "
            "last."
        ),
        "hl.removed_team": "Removed team",
        "hl.remove_file": "Remove word list",
        "hl.line_error": "{file}, line {number}: {error}",
        "hl.error_columns": (
            "Expected two columns, the word and its value, but found {count}."
        ),
        "hl.error_separator": (
            "Separate the word and its value with a semicolon or a tab."
        ),
        "hl.error_word": "The word is missing.",
        "hl.error_number": (
            "\"{value}\" is not a number. Write digits with at most one "
            "decimal point or comma, for example 1234.5 or 1234,5."
        ),
        "hl.too_few_items": "{file}: A word list needs at least two words.",
        "hl.set_error": "{name}: {error}",
        "hl.no_sets": "Load the word list of at least one round.",
        "hl.start": "Start game",
        "hl.set_heading": "Round {number} of {count}: {name}",
        "hl.question": "{team}: higher or lower?",
        "hl.higher": "Higher",
        "hl.lower": "Lower",
        "hl.guessed": "{team} says: {guess}",
        "hl.correct": "Correct! {team} stays in.",
        "hl.wrong": "Wrong! {team} is out.",
        "hl.next_team": "Next team",
        "hl.words_left": "Words left: {count}",
        "hl.out_of_words": (
            "No words are left. The teams still in share first place."
        ),
        "hl.set_result": "Result of this round",
        "hl.next_set": "Next round",
        "hl.host_controls": "Host controls",
        "hl.undo": "Take back last guess",
        "hl.abandon": "Abandon game",
        "hl.abandon_caption": (
            "Goes back to the setup. The word lists are kept, nothing is saved."
        ),
        "nom.default_name": "Name One More",
        "nom.setup_caption": (
            "The host names a category, and the teams in turn name one more "
            "thing that fits it. A team that repeats an answer, names "
            "something wrong or runs out of time is out. The last team in "
            "wins the round."
        ),
        "nom.team_order": "Team order",
        "nom.order_leaderboard": "Last place first",
        "nom.order_random": "Random",
        "nom.order_leaderboard_caption": (
            "The last-placed team goes first and the leading team goes last. "
            "Going first is an advantage, because more answers are left. The "
            "order is the same in every round."
        ),
        "nom.order_random_caption": (
            "Every round gets its own random order."
        ),
        "nom.category": "Category",
        "nom.category_placeholder": (
            "for example rivers in Europe, or enter it when the round starts"
        ),
        "nom.turn_seconds": "Seconds per turn",
        "nom.turn_seconds_help": "0 means no timer.",
        "nom.letters": "Use each first letter once",
        "nom.letters_help": (
            "Every answer uses up its first letter. A letter that has been "
            "used cannot be used again in this round."
        ),
        "nom.seconds_error": (
            "{round}: The seconds per turn cannot be negative."
        ),
        "nom.start": "Start game",
        "nom.round_heading": "Round {number} of {count}",
        "nom.first_team": "{team} starts.",
        "nom.start_round": "Start round",
        "nom.turn": "{team}, name one more!",
        "nom.valid": "✓ Valid",
        "nom.out": "✗ Out",
        "nom.letters_caption": (
            "Click the first letter of a valid answer."
        ),
        "nom.no_letters_left": "All letters have been used.",
        "nom.time_up": "Time!",
        "nom.undo": "Take back last click",
        "nom.winner": "{team} wins this round!",
        "nom.ended_early": (
            "The round was ended. The teams still in share first place."
        ),
        "nom.round_result": "Result of this round",
        "nom.next_round": "Next round",
        "nom.host_controls": "Host controls",
        "nom.end_round": "End round now",
        "nom.end_round_caption": (
            "For example when the category is used up. The teams still in "
            "share first place."
        ),
        "nom.abandon": "Abandon game",
        "nom.abandon_caption": (
            "Goes back to the setup. Nothing is saved."
        ),
        "nom.teams_changed": (
            "The teams were changed after this game started. Removed teams "
            "are left out when saving. Added teams do not play and are ranked "
            "last."
        ),
        "nom.removed_team": "Removed team",
        "map.default_name": "Name the Map Point",
        "map.team_order": "Team order",
        "map.order_leaderboard": "Last place first",
        "map.order_random": "Random",
        "map.order_leaderboard_caption": (
            "The last-placed team goes first and the leading team goes last. "
            "Going first is an advantage, because more places are left. The "
            "order is the same in every round."
        ),
        "map.order_random_caption": "Every round gets its own random order.",
        "map.round_name": "Category",
        "map.round_name_placeholder": "for example capitals of Europe",
        "map.mode": "Mode",
        "map.mode_point": "Pick and name",
        "map.mode_name": "Name any place",
        "map.turn_seconds": "Seconds per turn",
        "map.turn_seconds_help": "0 means no timer.",
        "map.file": "Places (CSV or text file)",
        "map.file_loaded": "{file}: {count} places loaded.",
        "map.download": "Download the list with positions",
        "map.download_suffix": " with positions",
        "map.preview": "Show the map with all names",
        "map.preview_help": (
            "For checking the places before the game. Do not turn this on "
            "while the screen is shared."
        ),
        "map.remove_file": "Remove list",
        "map.column_name": "Name",
        "map.column_lat": "Latitude",
        "map.column_lon": "Longitude",
        "map.round_error": "{name}: {error}",
        "map.seconds_error": "The seconds per turn cannot be negative.",
        "map.line_error": "{file}, line {number}: {error}",
        "map.error_columns": (
            "Found {count} columns. Write the name, latitude and longitude, "
            "or only the name."
        ),
        "map.error_name": "The name is missing, or has no letters.",
        "map.error_number": (
            "\"{value}\" is not a number. Use a dot or a comma as the decimal "
            "separator, for example 52.52."
        ),
        "map.error_duplicate": "This place is already in line {line}.",
        "map.too_few_points": "{file}: A round needs at least two places.",
        "map.looking_up": "Looking up places online ({count})...",
        "map.no_rounds": "Load the list of places for at least one round.",
        "map.start": "Start game",
        "map.teams_changed": (
            "The teams were changed after this game started. Removed teams "
            "are left out when saving. Added teams do not play and are ranked "
            "last."
        ),
        "map.round_heading": "Round {number} of {count}",
        "map.check_again": "Check connection again",
        "map.first_team": "{count} places. {team} starts.",
        "map.start_round": "Start round",
        "map.turn_point": "{team}, pick a point and name it!",
        "map.turn_name": "{team}, name a place on the map!",
        "map.time_up": "Time!",
        "map.points_left": "Still hidden: {count} of {total} points.",
        "map.click_point": "Click the point the team picks.",
        "map.out": "✗ Out",
        "map.decide": "Is the answer right?",
        "map.right": "✓ Right",
        "map.wrong": "✗ Wrong, out",
        "map.answer": "Named place",
        "map.answer_placeholder": "Type it and press Enter",
        "map.check": "Check",
        "map.click_named_point": (
            "Or click its point on the map, if you know where it is."
        ),
        "map.check_revealed": (
            "{answer} is already revealed, or lies close to a revealed point. "
            "Click Out."
        ),
        "map.check_near": (
            "{answer} is close to point {point}. Does the answer count for "
            "this point?"
        ),
        "map.winner": "{team} wins this round!",
        "map.ended_early": (
            "The round was ended. The teams still in share first place."
        ),
        "map.all_revealed": (
            "All points are revealed. The teams still in share first place."
        ),
        "map.round_result": "Result of this round",
        "map.next_round": "Next round",
        "map.undo": "Take back last step",
        "map.host_controls": "Host controls",
        "map.end_round": "End round now",
        "map.abandon": "Abandon game",
        "map.abandon_caption": (
            "Goes back to the setup. The lists are kept, but nothing is "
            "saved."
        ),
        "map.setup_caption": (
            "The map shows numbered points without names. The teams take "
            "turns naming them. A wrong answer or no answer in time puts the "
            "team out, and the last team still in wins the round. The map "
            "background and looking up places need an internet connection; "
            "without one, the game still works if the lists contain "
            "positions."
        ),
        "map.mode_point_caption": (
            "The team picks a point and names it. The host clicks the point, "
            "reveals its name and decides. After a wrong answer the team is "
            "out, and the point stays revealed."
        ),
        "map.mode_name_caption": (
            "The team names any place that is still hidden. The host types it "
            "in. If it is one of the points, the point is revealed. If it is "
            "close to a hidden point, the host decides. Otherwise a red cross "
            "shows where it really is, and the host clicks Out."
        ),
        "map.file_caption": (
            "One place per line: name, latitude and longitude, for example "
            "`Berlin;52.52;13.40`. Separate the columns with semicolons or "
            "tabs. If you do not know the position, write only the name: it "
            "is then looked up online. Only the number of places is shown "
            "here, so that the screen can be shared."
        ),
        "map.download_help": (
            "Contains the positions that were looked up, so the next game "
            "does not need to look them up again. Check them first with \"Show "
            "the map with all names\"."
        ),
        "map.few_points": (
            "Few places for {teams} teams: the points may run out before only "
            "one team is left. Then the teams still in share first place."
        ),
        "map.round_skipped": (
            "{round} has no list of places and is not played."
        ),
        "map.error_lat_range": (
            "\"{value}\" is not a latitude. It must be between -90 and 90."
        ),
        "map.error_lon_range": (
            "\"{value}\" is not a longitude. It must be between -180 and 180."
        ),
        "map.lookup_offline": (
            "{file}: Some places have no position, and there is no internet "
            "connection to look them up. Add the positions to the file, or "
            "try again when online. Lines: {lines}"
        ),
        "map.not_found": (
            "{file}: Some places were not found online. Check the spelling, "
            "or add their positions to the file. Lines: {lines}"
        ),
        "map.offline": (
            "No internet connection. The map cannot be loaded, only the "
            "points are shown, and places that are not one of the points "
            "cannot be looked up. You can still play: click the points and "
            "decide yourself. The other games are not affected."
        ),
        "map.picked": "Point {point}",
        "map.reveal": "Reveal name",
        "map.check_near_as": (
            "{answer} was found online as {place}, close to point {point}. "
            "Does the answer count for this point?"
        ),
        "map.check_miss": (
            "{answer} is not one of the points. The red cross shows where it "
            "really is. Click Out."
        ),
        "map.check_miss_as": (
            "{answer} is not one of the points. It was found online as "
            "{place}; the red cross shows where it is. Click Out."
        ),
        "map.check_not_found": (
            "{answer} was not found among the points or online. Check the "
            "spelling, click its point, or click Out."
        ),
        "map.check_offline": (
            "{answer} is not one of the points, and it cannot be looked up "
            "without an internet connection. Click its point if the answer is "
            "right, or click Out."
        ),
        "map.check_refused": (
            "{answer} is not one of the points. The search for places did not "
            "answer; try again in a moment, click its point if the answer is "
            "right, or click Out."
        ),
        "map.last_right": "✓ {name} ({team})",
        "map.last_wrong": "✗ {name} ({team})",
        "map.end_round_caption": (
            "For example when no team can name another point. The teams still "
            "in share first place."
        ),
        "map.lookup_refused": (
            "{file}: The search for places did not answer. Try again in a "
            "moment, or add the positions to the file. Lines: {lines}"
        ),
        "map.picked_hint": (
            "Reveal the name, or click another point if a different one was "
            "meant."
        ),
        "map.removed_team": "Removed team",
        "history.empty": "No games have been saved yet.",
        "history.mode_caption": "Mode: {mode} / {input_mode} input{suffix}",
        "history.game_points": "game points",
        "history.evening_points": "evening points",
        "history.remove_entry": "Remove this entry",
        "history.point_direction_penalty": " / penalty points",
        "history.point_direction_score": " / score points",
        "history.mode.simple": "simple",
        "history.mode.multi_round": "multi round",
        "history.mode.cutting": "cutting",
        "history.mode.higher_lower": "higher / lower",
        "history.mode.name_one_more": "name one more",
        "history.mode.map_points": "name the map point",
        "history.mode.direct_ranking": "direct ranking",
        "history.input_mode.rank": "rank",
        "history.input_mode.points": "points",
        "dialog.close": "Close",
        "dialog.cancel": "Cancel",
        "dialog.abandon_title": "Abandon this game?",
        "dialog.abandon_warning": (
            "The current game will be lost and cannot be restored. No result "
            "will be saved. The points from earlier games are kept."
        ),
        "dialog.abandon_confirm": "Abandon game",
        "dialog.abandon_cancel": "Keep playing",
        "dialog.discard_title": "Discard the interrupted game?",
        "dialog.discard_warning": (
            "The interrupted game will be lost and cannot be restored. No "
            "result will be saved. The points from earlier games are kept."
        ),
        "dialog.discard_confirm": "Discard game",
        "dialog.discard_cancel": "Keep it",
        "dialog.replace_title": "Start a new game?",
        "dialog.replace_warning": (
            "There is an interrupted game. It will be lost when a new one "
            "starts."
        ),
        "dialog.replace_confirm": "Start new game",
        "dialog.replace_cancel": "Go back",
        "dialog.delete_game_title": "Remove Game History Entry",
        "dialog.delete_missing": "This game entry no longer exists.",
        "dialog.delete_question": (
            "Remove `{game_name}` from the game history?"
        ),
        "dialog.delete_warning": (
            "This will also remove this game's contribution from the evening "
            "scoreboard."
        ),
        "dialog.delete_confirm": "Remove entry",
        "dialog.reset_title": "Reset Game Night Session",
        "dialog.reset_choice": "Choose what to reset.",
        "dialog.reset_continue": "Continue with current game night",
        "dialog.reset_results": "Reset results and keep teams",
        "dialog.reset_all": "Reset whole session including teams",
        "dialog.reset_results_warning": (
            "All game history, all evening points and all running or "
            "interrupted games will be removed. Teams stay configured."
        ),
        "dialog.reset_all_warning": (
            "All teams, the game history, all evening points and all running "
            "or interrupted games will be removed."
        ),
        "dialog.reset_none_info": "No saved data will be changed.",
        "dialog.apply_selection": "Apply selection",
        "dialog.tie_title": "Tie detected",
        "dialog.tie_intro": (
            "This game result contains at least one tie. You can keep the tie "
            "scoring, enter the result of a tie-break, or abort the save."
        ),
        "dialog.tie_handling": "Tie handling",
        "dialog.tie_use_scoring": "Use tie scoring",
        "dialog.tie_resolve": "Resolve tied teams after tie-break",
        "dialog.tie_abort_return": "Abort save and return to game",
        "dialog.tie_same_points": (
            "The tied teams will receive the same evening points."
        ),
        "dialog.tie_save_with_ties": "Save with ties",
        "dialog.tie_no_save": "No game result will be saved.",
        "dialog.tie_abort_save": "Abort save",
        "dialog.tie_for_rank": "Tie for rank #{rank}",
        "dialog.tie_assign_caption": (
            "Assign each tied team a unique tie-break place. Place 1 is the "
            "best team within this tied group."
        ),
        "dialog.tie_place": "{place}. within tied group",
        "dialog.tie_duplicate_places": (
            "Each tied team needs a unique tie-break place."
        ),
        "dialog.tie_save_resolved": "Save resolved order",
        "storage.save_failed": (
            "Nothing was saved or changed, because a file in the data folder "
            "cannot be written. Close other programs that have it open, such "
            "as an editor, and try again."
        ),
        "recovery.title": "Saved game night cannot be read",
        "recovery.explanation": (
            "The file data/state.json is damaged. It will be kept as a copy, "
            "whichever option you choose."
        ),
        "recovery.backup_info": (
            "Latest readable backup: {saved_at} · {teams} teams · "
            "{games} games"
        ),
        "recovery.no_backup": "No readable backup was found.",
        "recovery.restore": "Restore backup",
        "recovery.start_fresh": "Start a new game night",
        "validation.add_team_first": "Add at least one team first.",
        "validation.missing_rank": "The rank is missing.",
        "validation.unknown_teams": "Ranking contains unknown teams.",
        "validation.rank_range": "Ranks must be between 1 and {team_count}.",
        "validation.tie_pattern": (
            "Rank {rank} does not fit, the next possible rank is "
            "{expected_rank}. Ranks are skipped after a tie, for example "
            "1, 2, 2, 4."
        ),
        "validation.ranking_valid": "Ranking is valid.",
        "validation.tie_break_missing": (
            "Tie-break places must cover the tied teams."
        ),
        "validation.tie_break_unique": (
            "Tie-break places must be unique and consecutive."
        ),
    },
    "de": {
        "app.title": "Spieleabend-Punktestand",
        "app.short_title": "Spieleabend",
        "nav.language": "Sprache",
        "nav.section.overview": "Überblick",
        "nav.section.results": "Ergebnisse eintragen",
        "nav.section.play": "Spielen",
        "nav.menu.simple_game": "Einfaches Spiel",
        "nav.menu.multi_round_game": "Mehrrundiges Spiel",
        "nav.menu.cutting_game": "Schneidespiel",
        "nav.menu.higher_lower_game": "Größer / Kleiner",
        "nav.menu.name_one_more_game": "Einer geht noch",
        "nav.menu.map_points_game": "Kartenpunkte benennen",
        "nav.menu.history": "Spielverlauf",
        "nav.interrupted": "{name} (läuft)",
        "nav.scoreboard": "Punktestand",
        "nav.teams": "Teams",
        "nav.simple_game": "Einfaches Spiel",
        "nav.multi_round_game": "Mehrrundiges Spiel",
        "nav.cutting_game": "Schneidespiel",
        "nav.higher_lower_game": "Größer / Kleiner",
        "nav.name_one_more_game": "Einer geht noch",
        "nav.map_points_game": "Kartenpunkte benennen",
        "nav.history": "Spielverlauf",
        "scoreboard.empty": "Füge vor dem ersten Spiel Teams hinzu.",
        "scoreboard.current_leader": "Aktuelle Führung",
        "scoreboard.current_leaders": "Gemeinsam in Führung",
        "scoreboard.leader_points": "{points} Punkte",
        "scoreboard.row_meta": "{wins} Siege · {played} Spiele",
        "scoreboard.compact_title": "Gesamter Abend",
        "scoreboard.rank": "Platz",
        "scoreboard.name": "Name",
        "scoreboard.points": "Punkte",
        "teams.saved_warning": (
            "Es wurden bereits Spiele gespeichert. Die Teamkonfiguration "
            "sollte nach Beginn des Abends unverändert bleiben."
        ),
        "teams.name": "Teamname",
        "teams.color": "Teamfarbe",
        "teams.add": "Team hinzufügen",
        "teams.configured": "Konfigurierte Teams",
        "teams.none": "Noch keine Teams.",
        "teams.color_collapsed": "Farbe",
        "teams.remove": "Entfernen",
        "teams.reset_title": "Sitzung zurücksetzen",
        "teams.reset_caption": (
            "Hier kannst du gespeicherte Ergebnisse löschen oder den "
            "Spieleabend neu starten."
        ),
        "teams.reset_button": "Spieleabend zurücksetzen",
        "teams.name_empty": "Der Teamname darf nicht leer sein.",
        "teams.name_unique": "Teamnamen müssen eindeutig sein.",
        "game.need_two_teams": (
            "Füge mindestens zwei Teams hinzu, bevor du Ergebnisse speicherst."
        ),
        "game.input_mode": "Eingabemodus",
        "game.input_points": "Punktemodus",
        "game.input_rank": "Platzierungsmodus",
        "game.point_scoring": "Punktewertung",
        "game.score_points": "Pluspunkte",
        "game.penalty_points": "Strafpunkte",
        "game.penalty_caption": (
            "Weniger Strafpunkte ergeben eine bessere Platzierung."
        ),
        "game.score_caption": (
            "Mehr Pluspunkte ergeben eine bessere Platzierung."
        ),
        "game.tie_pattern_caption": (
            "Gleichstände werden mit übersprungenen Plätzen gewertet. Dies führt zum "
            "Beispiel zu 1, 2, 2, 4."
        ),
        "game.name": "Spielname",
        "game.save_result": "Ergebnis speichern",
        "game.rounds": "Runden",
        "game.current_round": "Aktuelle Runde",
        "game.round_label": "Runde {number}",
        "game.round_inputs": "Rundeneingaben",
        "game.final_ranking_caption": (
            "Trage direkt die Platzierung ein, wenn das Spiel direkt Platzierungen produziert und nur diese eingegeben werden soll."
        ),
        "game.end_and_save": "Spiel beenden und Ergebnis speichern",
        "game.name_empty": "Der Spielname darf nicht leer sein.",
        "game.missing_points": (
            "Es fehlen Punkte für: {teams}. Gib 0 ein, wenn ein Team keine "
            "Punkte hat."
        ),
        "game.missing_round_points": (
            "In Runde {number} fehlen Punkte für: {teams}. Gib 0 ein, wenn ein "
            "Team keine Punkte hat."
        ),
        "game.no_points": (
            "Gib vor dem Speichern die Punkte von mindestens einer Runde ein."
        ),
        "game.teams_changed": (
            "Die Teams wurden in einem anderen Fenster geändert. Prüfe die "
            "Eingaben und speichere erneut."
        ),
        "game.already_saved": (
            "Das Ergebnis dieses Spiels wurde schon gespeichert, vermutlich in "
            "einem anderen Fenster. Du kannst das Spiel hier abbrechen, das "
            "gespeicherte Ergebnis bleibt erhalten."
        ),
        "game.continued_elsewhere": (
            "Dieses Spiel wurde in einem anderen Fenster fortgesetzt, deshalb "
            "wird das Ergebnis hier nicht gespeichert. Spiele es dort zu Ende "
            "oder lade diese Seite neu und setze es hier mit dem Stand aus dem "
            "anderen Fenster fort."
        ),
        "running.title": "Unterbrochenes Spiel",
        "running.found": (
            "{name}: Runde {number} von {count}, zuletzt gespeichert: {time}."
        ),
        "running.other_window": (
            "Falls das Spiel noch in einem anderen Fenster offen ist, spiele "
            "nur in einem davon weiter."
        ),
        "running.continue": "Fortsetzen",
        "running.discard": "Verwerfen",
        "running.taken_over": (
            "Dieses Spiel wurde in einem anderen Fenster fortgesetzt oder "
            "beendet. Falls es noch läuft, spiele nur dort weiter. Was du "
            "hier machst, wird nicht mehr gespeichert."
        ),
        "running.unreadable": (
            "Die App kann gerade nicht prüfen, ob noch ein Spiel läuft. "
            "Versuche es gleich noch einmal."
        ),
        "running.save_failed": (
            "Der Stand dieses Spiels kann gerade nicht gespeichert werden. Du "
            "kannst weiterspielen, aber lade die Seite nicht neu."
        ),
        "game.invalid_ranking_input": "Ungültige Platzierungseingabe.",
        "game.invalid_round_input": "Ungültige Rundeneingabe.",
        "game.invalid_point_scoring_input": "Ungültige Punktewertung.",
        "cutting.default_name": "Schneide-Challenge",
        "cutting.objects_rounds": "Objekte / Runden",
        "cutting.live_performance": "Live-Schneideleistung",
        "cutting.game_totals": "Gesamtergebnis",
        "cutting.object": "Objekt",
        "cutting.object_default": "Objekt {number}",
        "cutting.part_a_weight": "Gewicht Teil A",
        "cutting.part_b_weight": "Gewicht Teil B",
        "cutting.round_heading": "Runde {number}: {object_name}",
        "cutting.round_winner_points": "{points} Rundensiegerpunkte",
        "cutting.balance_label": "Schnittabweichung",
        "cutting.points_short": "Pkt.",
        "cutting.invalid_weights": (
            "Runde {number} enthält ungültige Gewichtsdaten."
        ),
        "cutting.missing_weights": (
            "Runde {number} ist unvollständig für: {teams}. Gib beide "
            "Teilgewichte ein, jeweils größer als 0."
        ),
        "cutting.no_weights": (
            "Gib vor dem Speichern die Gewichte für mindestens eine Runde ein."
        ),
        "hl.default_name": "Größer / Kleiner",
        "hl.setup_caption": (
            "Lade jede Wortliste aus einer Datei, damit kein Wert auf dem "
            "geteilten Bildschirm erscheint. Die Wörter werden beim Spielstart "
            "gemischt, und jeder Wert wird erst beim Aufdecken angezeigt."
        ),
        "hl.team_order": "Reihenfolge der Teams",
        "hl.order_leaderboard": "Nach Punktestand",
        "hl.order_random": "Zufällig",
        "hl.order_leaderboard_caption": (
            "Das führende Team beginnt, das letztplatzierte Team ist zuletzt "
            "dran. Wer später dran ist, hat einen Vorteil. Die Reihenfolge "
            "gilt für alle Runden."
        ),
        "hl.order_random_caption": (
            "Die Reihenfolge wird zu Beginn jeder Runde neu ausgelost."
        ),
        "hl.sets": "Runden (je eine Wortliste)",
        "hl.set_name": "Kategorie",
        "hl.unit": "Einheit",
        "hl.unit_placeholder": "z. B. m, €, Jahre",
        "hl.file": "Wortliste (CSV- oder Textdatei)",
        "hl.file_caption": (
            "Zwei Spalten: das Wort und sein Wert, getrennt durch Semikolon "
            "oder Tabulator. Eine Kopfzeile wird übersprungen. Als "
            "Dezimaltrennzeichen gehen Komma oder Punkt, ohne "
            "Tausendertrennzeichen."
        ),
        "hl.file_loaded": "{file}: {count} Wörter geladen.",
        "hl.header_skipped": "Übersprungene Kopfzeile: {header}",
        "hl.teams_changed": (
            "Die Teams wurden nach dem Start dieses Spiels geändert. "
            "Entfernte Teams werden beim Speichern weggelassen. Neue Teams "
            "spielen nicht mit und kommen auf den letzten Platz."
        ),
        "hl.removed_team": "Entferntes Team",
        "hl.remove_file": "Wortliste entfernen",
        "hl.line_error": "{file}, Zeile {number}: {error}",
        "hl.error_columns": (
            "Erwartet werden zwei Spalten, das Wort und sein Wert. Gefunden: "
            "{count}."
        ),
        "hl.error_separator": (
            "Trenne das Wort und seinen Wert mit einem Semikolon oder "
            "Tabulator."
        ),
        "hl.error_word": "Das Wort fehlt.",
        "hl.error_number": (
            "„{value}“ ist keine Zahl. Schreibe Ziffern mit höchstens einem "
            "Dezimalkomma oder -punkt, zum Beispiel 1234,5 oder 1234.5."
        ),
        "hl.too_few_items": (
            "{file}: Eine Wortliste braucht mindestens zwei Wörter."
        ),
        "hl.set_error": "{name}: {error}",
        "hl.no_sets": "Lade die Wortliste für mindestens eine Runde.",
        "hl.start": "Spiel starten",
        "hl.set_heading": "Runde {number} von {count}: {name}",
        "hl.question": "{team}: größer oder kleiner?",
        "hl.higher": "Größer",
        "hl.lower": "Kleiner",
        "hl.guessed": "{team} sagt: {guess}",
        "hl.correct": "Richtig! {team} ist weiter dabei.",
        "hl.wrong": "Falsch! {team} ist raus.",
        "hl.next_team": "Nächstes Team",
        "hl.words_left": "Verbleibende Wörter: {count}",
        "hl.out_of_words": (
            "Es sind keine Wörter mehr übrig. Die Teams, die noch dabei sind, "
            "teilen sich Platz 1."
        ),
        "hl.set_result": "Ergebnis dieser Runde",
        "hl.next_set": "Nächste Runde",
        "hl.host_controls": "Spielleitung",
        "hl.undo": "Letzten Tipp zurücknehmen",
        "hl.abandon": "Spiel abbrechen",
        "hl.abandon_caption": (
            "Zurück zur Vorbereitung. Die Wortlisten bleiben erhalten, es wird "
            "nichts gespeichert."
        ),
        "nom.default_name": "Einer geht noch",
        "nom.setup_caption": (
            "Die Spielleitung nennt eine Kategorie, und die Teams nennen "
            "reihum noch etwas, das dazu passt. Wer etwas wiederholt, etwas "
            "Falsches nennt oder zu lange braucht, ist raus. Das letzte Team "
            "gewinnt die Runde."
        ),
        "nom.team_order": "Reihenfolge der Teams",
        "nom.order_leaderboard": "Letzter zuerst",
        "nom.order_random": "Zufällig",
        "nom.order_leaderboard_caption": (
            "Das letztplatzierte Team beginnt, das führende Team ist zuletzt "
            "dran. Wer früher dran ist, hat einen Vorteil, weil noch mehr "
            "Antworten übrig sind. Die Reihenfolge gilt für alle Runden."
        ),
        "nom.order_random_caption": (
            "Jede Runde bekommt ihre eigene, zufällige Reihenfolge."
        ),
        "nom.category": "Kategorie",
        "nom.category_placeholder": (
            "z. B. Flüsse in Europa, oder erst beim Rundenstart eintragen"
        ),
        "nom.turn_seconds": "Sekunden pro Zug",
        "nom.turn_seconds_help": "0 heißt ohne Timer.",
        "nom.letters": "Jeden Anfangsbuchstaben nur einmal",
        "nom.letters_help": (
            "Jede Antwort verbraucht ihren Anfangsbuchstaben. Ein benutzter "
            "Buchstabe kann in dieser Runde nicht mehr verwendet werden."
        ),
        "nom.seconds_error": (
            "{round}: Die Sekunden pro Zug dürfen nicht negativ sein."
        ),
        "nom.start": "Spiel starten",
        "nom.round_heading": "Runde {number} von {count}",
        "nom.first_team": "{team} beginnt.",
        "nom.start_round": "Runde starten",
        "nom.turn": "{team}, einer geht noch!",
        "nom.valid": "✓ Gültig",
        "nom.out": "✗ Raus",
        "nom.letters_caption": (
            "Klicke den Anfangsbuchstaben einer gültigen Antwort an."
        ),
        "nom.no_letters_left": "Alle Buchstaben sind verbraucht.",
        "nom.time_up": "Zeit!",
        "nom.undo": "Letzten Klick zurücknehmen",
        "nom.winner": "{team} gewinnt diese Runde!",
        "nom.ended_early": (
            "Die Runde wurde beendet. Die Teams, die noch dabei sind, teilen "
            "sich Platz 1."
        ),
        "nom.round_result": "Ergebnis dieser Runde",
        "nom.next_round": "Nächste Runde",
        "nom.host_controls": "Spielleitung",
        "nom.end_round": "Runde jetzt beenden",
        "nom.end_round_caption": (
            "Zum Beispiel, wenn die Kategorie erschöpft ist. Die Teams, die "
            "noch dabei sind, teilen sich Platz 1."
        ),
        "nom.abandon": "Spiel abbrechen",
        "nom.abandon_caption": (
            "Zurück zur Vorbereitung. Es wird nichts gespeichert."
        ),
        "nom.teams_changed": (
            "Die Teams wurden nach dem Start dieses Spiels geändert. "
            "Entfernte Teams werden beim Speichern weggelassen. Neue Teams "
            "spielen nicht mit und kommen auf den letzten Platz."
        ),
        "nom.removed_team": "Entferntes Team",
        "map.default_name": "Kartenpunkte benennen",
        "map.team_order": "Reihenfolge der Teams",
        "map.order_leaderboard": "Letzter zuerst",
        "map.order_random": "Zufällig",
        "map.order_leaderboard_caption": (
            "Das letztplatzierte Team beginnt, das führende Team ist zuletzt "
            "dran. Wer früh dran ist, hat einen Vorteil, weil noch mehr Punkte "
            "übrig sind. Die Reihenfolge ist in jeder Runde gleich."
        ),
        "map.order_random_caption": (
            "Jede Runde bekommt ihre eigene zufällige Reihenfolge."
        ),
        "map.round_name": "Kategorie",
        "map.round_name_placeholder": "z. B. Hauptstädte Europas",
        "map.mode": "Modus",
        "map.mode_point": "Punkt wählen und benennen",
        "map.mode_name": "Beliebigen Ort nennen",
        "map.turn_seconds": "Sekunden pro Zug",
        "map.turn_seconds_help": "0 heißt ohne Timer.",
        "map.file": "Orte (CSV- oder Textdatei)",
        "map.file_loaded": "{file}: {count} Orte geladen.",
        "map.download": "Liste mit Positionen herunterladen",
        "map.download_suffix": " mit Positionen",
        "map.preview": "Karte mit allen Namen zeigen",
        "map.preview_help": (
            "Zum Prüfen der Orte vor dem Spiel. Nicht einschalten, während der "
            "Bildschirm geteilt wird."
        ),
        "map.remove_file": "Liste entfernen",
        "map.column_name": "Name",
        "map.column_lat": "Breitengrad",
        "map.column_lon": "Längengrad",
        "map.round_error": "{name}: {error}",
        "map.seconds_error": "Die Sekunden pro Zug dürfen nicht negativ sein.",
        "map.line_error": "{file}, Zeile {number}: {error}",
        "map.error_name": "Der Name fehlt oder hat keine Buchstaben.",
        "map.error_duplicate": "Dieser Ort steht schon in Zeile {line}.",
        "map.too_few_points": "{file}: Eine Runde braucht mindestens zwei Orte.",
        "map.looking_up": "Orte werden online nachgeschlagen ({count}) …",
        "map.no_rounds": "Lade die Liste der Orte für mindestens eine Runde.",
        "map.start": "Spiel starten",
        "map.teams_changed": (
            "Die Teams wurden nach dem Start dieses Spiels geändert. "
            "Entfernte Teams werden beim Speichern weggelassen. Neue Teams "
            "spielen nicht mit und kommen auf den letzten Platz."
        ),
        "map.round_heading": "Runde {number} von {count}",
        "map.check_again": "Verbindung erneut prüfen",
        "map.first_team": "{count} Orte. {team} beginnt.",
        "map.start_round": "Runde starten",
        "map.turn_point": "{team}, wählt einen Punkt und benennt ihn!",
        "map.turn_name": "{team}, nennt einen Ort auf der Karte!",
        "map.time_up": "Zeit!",
        "map.points_left": "Noch verdeckt: {count} von {total} Punkten.",
        "map.click_point": "Klicke auf den Punkt, den das Team wählt.",
        "map.out": "✗ Raus",
        "map.decide": "Hat das Team richtig geantwortet?",
        "map.right": "✓ Richtig",
        "map.wrong": "✗ Falsch, raus",
        "map.answer": "Genannter Ort",
        "map.answer_placeholder": "Eintippen und Enter drücken",
        "map.check": "Prüfen",
        "map.check_revealed": (
            "{answer} ist schon aufgedeckt oder liegt direkt bei einem "
            "aufgedeckten Punkt. Klicke auf Raus."
        ),
        "map.check_near": (
            "{answer} liegt nahe bei Punkt {point}. Zählt die Antwort für "
            "diesen Punkt?"
        ),
        "map.winner": "{team} gewinnt diese Runde!",
        "map.round_result": "Ergebnis dieser Runde",
        "map.next_round": "Nächste Runde",
        "map.undo": "Letzten Schritt zurücknehmen",
        "map.host_controls": "Spielleitung",
        "map.end_round": "Runde jetzt beenden",
        "map.abandon": "Spiel abbrechen",
        "map.abandon_caption": (
            "Zurück zur Vorbereitung. Die Listen bleiben erhalten, es wird "
            "nichts gespeichert."
        ),
        "map.setup_caption": (
            "Die Karte zeigt nummerierte Punkte ohne Namen. Die Teams nennen "
            "sie reihum. Wer falsch oder zu spät antwortet, ist raus. Das "
            "Team, das zuletzt übrig bleibt, gewinnt die Runde. Für die "
            "Landkarte und das Nachschlagen von Orten ist Internet nötig; "
            "ohne Internet läuft das Spiel trotzdem, wenn die Listen "
            "Positionen enthalten."
        ),
        "map.mode_point_caption": (
            "Das Team wählt einen Punkt und nennt seinen Namen. Die "
            "Spielleitung klickt den Punkt an, deckt den Namen auf und "
            "entscheidet. Bei einer falschen Antwort ist das Team raus, und "
            "der Punkt bleibt aufgedeckt."
        ),
        "map.mode_name_caption": (
            "Das Team nennt einen beliebigen Ort, der noch verdeckt ist. Die "
            "Spielleitung tippt ihn ein. Gehört er zu den Punkten, wird sein "
            "Punkt aufgedeckt. Liegt er nahe bei einem verdeckten Punkt, "
            "entscheidet die Spielleitung. Sonst zeigt ein rotes Kreuz, wo er "
            "wirklich liegt, und die Spielleitung klickt auf Raus."
        ),
        "map.file_caption": (
            "Ein Ort pro Zeile: Name, Breitengrad und Längengrad, z. B. "
            "`Berlin;52,52;13,40`. Trenne die Spalten mit Semikolon oder "
            "Tabulator. Kennst du die Position nicht, schreibe nur den Namen: "
            "Er wird dann online nachgeschlagen. Damit niemand die Lösung "
            "sieht, zeigt die App hier nur die Anzahl der Orte."
        ),
        "map.download_help": (
            "Enthält die nachgeschlagenen Positionen, damit sie beim nächsten "
            "Mal nicht wieder gesucht werden müssen. Prüfe sie vorher mit "
            "„Karte mit allen Namen zeigen“."
        ),
        "map.few_points": (
            "Wenige Orte für {teams} Teams: Die Punkte können ausgehen, bevor "
            "nur noch ein Team übrig ist. Dann teilen sich die Teams, die "
            "noch dabei sind, Platz 1."
        ),
        "map.round_skipped": (
            "{round} hat keine Liste mit Orten und wird nicht gespielt."
        ),
        "map.error_columns": (
            "{count} Spalten gefunden. Schreibe Name, Breitengrad und "
            "Längengrad oder nur den Namen."
        ),
        "map.error_number": (
            "„{value}“ ist keine Zahl. Nutze einen Punkt oder ein Komma als "
            "Dezimaltrennzeichen, z. B. 52,52."
        ),
        "map.error_lat_range": (
            "„{value}“ ist kein Breitengrad. Er muss zwischen -90 und 90 "
            "liegen."
        ),
        "map.error_lon_range": (
            "„{value}“ ist kein Längengrad. Er muss zwischen -180 und 180 "
            "liegen."
        ),
        "map.lookup_offline": (
            "{file}: Nicht jeder Ort hat eine Position, und ohne Internet "
            "kann sie nicht nachgeschlagen werden. Ergänze sie in der Datei "
            "oder versuche es später noch einmal. Betroffen: Zeile {lines}"
        ),
        "map.not_found": (
            "{file}: Nicht jeder Ort wurde online gefunden. Prüfe die "
            "Schreibweise oder ergänze die Position in der Datei. Betroffen: "
            "Zeile {lines}"
        ),
        "map.offline": (
            "Keine Internetverbindung: Die Landkarte kann nicht geladen "
            "werden, nur die Punkte sind zu sehen. Orte, die nicht zu den "
            "Punkten gehören, können nicht nachgeschlagen werden. Das Spiel "
            "läuft trotzdem: Klicke die Punkte an und entscheide selbst. Die "
            "anderen Spiele sind nicht betroffen."
        ),
        "map.picked": "Punkt {point}",
        "map.reveal": "Namen aufdecken",
        "map.click_named_point": (
            "Oder klicke den Punkt des genannten Orts direkt auf der Karte "
            "an."
        ),
        "map.check_near_as": (
            "{answer} wurde online als {place} gefunden, nahe bei Punkt "
            "{point}. Zählt die Antwort für diesen Punkt?"
        ),
        "map.check_miss": (
            "{answer} gehört nicht zu den Punkten. Das rote Kreuz zeigt, wo "
            "der Ort wirklich liegt. Klicke auf Raus."
        ),
        "map.check_miss_as": (
            "{answer} gehört nicht zu den Punkten. Online wurde {place} "
            "gefunden; das rote Kreuz zeigt, wo der Ort liegt. Klicke auf "
            "Raus."
        ),
        "map.check_not_found": (
            "{answer} wurde weder bei den Punkten noch online gefunden. Prüfe "
            "die Schreibweise oder klicke den Punkt an. Sonst ist das Team "
            "raus."
        ),
        "map.check_offline": (
            "{answer} gehört nicht zu den Punkten, und ohne Internet kann der "
            "Ort nicht nachgeschlagen werden. Klicke seinen Punkt an, wenn "
            "die Antwort stimmt, sonst auf Raus."
        ),
        "map.check_refused": (
            "{answer} gehört nicht zu den Punkten. Die Ortssuche hat nicht "
            "geantwortet; versuche es gleich noch einmal, klicke seinen Punkt "
            "an, wenn die Antwort stimmt, oder klicke auf Raus."
        ),
        "map.last_right": "✓ {name} ({team})",
        "map.last_wrong": "✗ {name} ({team})",
        "map.ended_early": (
            "Die Runde wurde beendet. Die Teams, die noch dabei sind, teilen "
            "sich Platz 1."
        ),
        "map.all_revealed": (
            "Alle Punkte sind aufgedeckt. Die Teams, die noch dabei sind, "
            "teilen sich Platz 1."
        ),
        "map.end_round_caption": (
            "Zum Beispiel, wenn kein Team mehr einen Punkt findet. Die Teams, "
            "die noch dabei sind, teilen sich Platz 1."
        ),
        "map.lookup_refused": (
            "{file}: Die Ortssuche hat nicht geantwortet. Versuche es gleich "
            "noch einmal oder ergänze die Positionen in der Datei. Betroffen: "
            "Zeile {lines}"
        ),
        "map.picked_hint": (
            "Decke den Namen auf oder klicke einen anderen Punkt an, falls "
            "der gemeint war."
        ),
        "map.removed_team": "Entferntes Team",
        "history.empty": "Es wurden noch keine Spiele gespeichert.",
        "history.mode_caption": "Modus: {mode} / Eingabe: {input_mode}{suffix}",
        "history.game_points": "Spielpunkte",
        "history.evening_points": "Punkte für die Gesamtwertung",
        "history.remove_entry": "Diesen Eintrag entfernen",
        "history.point_direction_penalty": " / Strafpunkte",
        "history.point_direction_score": " / Pluspunkte",
        "history.mode.simple": "einfach",
        "history.mode.multi_round": "mehrrundig",
        "history.mode.cutting": "Schneiden",
        "history.mode.higher_lower": "Größer / Kleiner",
        "history.mode.name_one_more": "Einer geht noch",
        "history.mode.map_points": "Kartenpunkte benennen",
        "history.mode.direct_ranking": "direkte Platzierungen",
        "history.input_mode.rank": "Platz",
        "history.input_mode.points": "Punkte",
        "dialog.close": "Schließen",
        "dialog.cancel": "Abbrechen",
        "dialog.abandon_title": "Spiel wirklich abbrechen?",
        "dialog.abandon_warning": (
            "Der Stand dieses Spiels geht verloren und lässt sich nicht "
            "wiederherstellen. Es wird kein Ergebnis gespeichert. Die Punkte "
            "aus früheren Spielen bleiben erhalten."
        ),
        "dialog.abandon_confirm": "Spiel abbrechen",
        "dialog.abandon_cancel": "Weiterspielen",
        "dialog.discard_title": "Unterbrochenes Spiel verwerfen?",
        "dialog.discard_warning": (
            "Der Stand dieses Spiels geht verloren und lässt sich nicht "
            "wiederherstellen. Es wird kein Ergebnis gespeichert. Die Punkte "
            "aus früheren Spielen bleiben erhalten."
        ),
        "dialog.discard_confirm": "Spiel verwerfen",
        "dialog.discard_cancel": "Behalten",
        "dialog.replace_title": "Neues Spiel starten?",
        "dialog.replace_warning": (
            "Es gibt noch ein unterbrochenes Spiel. Es geht verloren, wenn du "
            "ein neues startest."
        ),
        "dialog.replace_confirm": "Neues Spiel starten",
        "dialog.replace_cancel": "Zurück",
        "dialog.delete_game_title": "Spielverlauf-Eintrag entfernen",
        "dialog.delete_missing": "Dieser Spieleintrag existiert nicht mehr.",
        "dialog.delete_question": (
            "`{game_name}` aus dem Spielverlauf entfernen?"
        ),
        "dialog.delete_warning": (
            "Dadurch wird auch der Beitrag dieses Spiels zum Punktestand des "
            "Abends entfernt."
        ),
        "dialog.delete_confirm": "Eintrag entfernen",
        "dialog.reset_title": "Spieleabend zurücksetzen",
        "dialog.reset_choice": "Wähle aus, was zurückgesetzt werden soll.",
        "dialog.reset_continue": "Mit aktuellem Spieleabend fortfahren",
        "dialog.reset_results": "Ergebnisse zurücksetzen und Teams behalten",
        "dialog.reset_all": "Ganze Sitzung inklusive Teams zurücksetzen",
        "dialog.reset_results_warning": (
            "Der gesamte Spielverlauf, alle Abendpunkte und alle laufenden "
            "oder unterbrochenen Spiele werden entfernt. Die Teams bleiben "
            "konfiguriert."
        ),
        "dialog.reset_all_warning": (
            "Alle Teams, der gesamte Spielverlauf, alle Abendpunkte und alle "
            "laufenden oder unterbrochenen Spiele werden entfernt."
        ),
        "dialog.reset_none_info": "Gespeicherte Daten werden nicht geändert.",
        "dialog.apply_selection": "Auswahl anwenden",
        "dialog.tie_title": "Gleichstand erkannt",
        "dialog.tie_intro": (
            "Dieses Spielergebnis enthält mindestens einen Gleichstand. Du "
            "kannst die Gleichstandswertung behalten, das Ergebnis eines "
            "Tie-Breaks eintragen oder das Speichern abbrechen."
        ),
        "dialog.tie_handling": "Umgang mit Gleichstand",
        "dialog.tie_use_scoring": "Standard Gleichstandswertung verwenden",
        "dialog.tie_resolve": "Gleichstand nach Tie-Break auflösen",
        "dialog.tie_abort_return": "Speichern abbrechen und zurück zum Spiel",
        "dialog.tie_same_points": (
            "Die Teams mit Gleichstand erhalten dieselben Abendpunkte."
        ),
        "dialog.tie_save_with_ties": "Mit Gleichständen speichern",
        "dialog.tie_no_save": "Es wird kein Spielergebnis gespeichert.",
        "dialog.tie_abort_save": "Speichern abbrechen",
        "dialog.tie_for_rank": "Gleichstand auf Platz #{rank}",
        "dialog.tie_assign_caption": (
            "Weise jedem Team mit Gleichstand einen eindeutigen Tie-Break-"
            "Platz zu. Platz 1 ist das beste Team innerhalb dieser Gruppe."
        ),
        "dialog.tie_place": "{place}. innerhalb der Gleichstandsgruppe",
        "dialog.tie_duplicate_places": (
            "Jedes Team mit Gleichstand benötigt einen eindeutigen Tie-Break-"
            "Platz."
        ),
        "dialog.tie_save_resolved": "Aufgelöste Reihenfolge speichern",
        "storage.save_failed": (
            "Es wurde nichts gespeichert oder geändert, weil eine Datei im "
            "Ordner data nicht geschrieben werden kann. Schließe andere "
            "Programme, in denen sie geöffnet ist, zum Beispiel einen Editor, "
            "und versuche es erneut."
        ),
        "recovery.title": "Gespeicherter Spieleabend nicht lesbar",
        "recovery.explanation": (
            "Die Datei data/state.json ist beschädigt. Sie bleibt als Kopie "
            "erhalten, egal wofür du dich entscheidest."
        ),
        "recovery.backup_info": (
            "Letztes lesbares Backup: {saved_at} · {teams} Teams · "
            "{games} Spiele"
        ),
        "recovery.no_backup": "Es wurde kein lesbares Backup gefunden.",
        "recovery.restore": "Backup wiederherstellen",
        "recovery.start_fresh": "Neuen Spieleabend starten",
        "validation.add_team_first": "Füge zuerst mindestens ein Team hinzu.",
        "validation.missing_rank": "Die Platzierung fehlt.",
        "validation.unknown_teams": "Die Platzierungsliste enthält unbekannte Teams.",
        "validation.rank_range": (
            "Platzierungen müssen zwischen 1 und {team_count} liegen."
        ),
        "validation.tie_pattern": (
            "Platz {rank} passt nicht, der nächste mögliche Platz ist "
            "{expected_rank}. Plätze werden nach einem Gleichstand "
            "übersprungen, zum Beispiel 1, 2, 2, 4."
        ),
        "validation.ranking_valid": "Die Platzierungsliste ist gültig.",
        "validation.tie_break_missing": (
            "Tie-Break-Plätze müssen alle Teams mit Gleichstand abdecken."
        ),
        "validation.tie_break_unique": (
            "Tie-Break-Plätze müssen eindeutig und fortlaufend sein."
        ),
    },
}


def normalize_locale(locale: str | None) -> str:
    if locale in LOCALES:
        return locale

    return DEFAULT_LOCALE


def t(locale: str | None, key: str, **values: object) -> str:
    locale = normalize_locale(locale)
    text = TRANSLATIONS.get(locale, {}).get(key)

    if text is None:
        text = TRANSLATIONS[DEFAULT_LOCALE].get(key, key)

    return text.format(**values)
