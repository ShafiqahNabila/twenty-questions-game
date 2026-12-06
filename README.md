# Twenty Questions

Twenty Questions is a guessing game. The game secretly picks one of ten things (an animal, a food, an object or a place)
and tells you only its category. You have **20 moves** to work out what it is. Each move is a yes/no question, a guess or
your one hint. An AI host answers every question with one word: **yes**, **no**, **sometimes** or **unclear**. Plain code,
not the AI, picks the secret, checks your guess and counts your moves. Players have their own accounts. Each player gets a
permanent game ID, saved games and a spot on the leaderboard.

## Play the game (no programming needed)

![The first-run pop-up](docs/setup-popup.png)

1. **Download** the installer for your computer from the [Releases page](../../releases/latest):
   - Windows 10 or 11 (64-bit): `TwentyQuestions-Setup-<version>.exe`
   - Linux (64-bit, Ubuntu 22.04+ or Debian 12+): `TwentyQuestions-<version>.AppImage`
2. **Run it.**
   - Windows: double-click the file, then click Next and Finish. If Windows says *"Windows protected your PC"*, click
     **More info**, then **Run anyway**. The installer is safe, but it is not code-signed.
   - Linux: right-click the file, choose Properties, then Permissions, and tick *Allow executing file as program*. Then
     double-click it. In a terminal you can run `chmod +x TwentyQuestions-*.AppImage` instead.
3. **Open the game** from the Start menu or the desktop icon (Windows), or double-click the AppImage (Linux). A small
   *Twenty Questions is running* window appears and your browser opens the game. **Closing that window stops the game.**
4. **First time only:** paste your OpenAI API key, press **Test key** and then **Save and play**. Add an email address and
   an *app password* only if you want **Forgot password** to work. Otherwise press **Skip email**.
5. **Create an account and play.**

### The rules

| Rule | What happens |
|---|---|
| The secret | One of ten things: elephant, penguin, pizza, banana, bicycle, guitar, umbrella, pyramid, moon, telescope. You are told its category |
| Your moves | Ask a yes/no question, make a guess, or use your hint |
| The budget | Every move uses one of your 20 moves, including a wrong guess and the hint |
| Answers | The host answers with exactly one word: yes, no, sometimes or unclear |
| Guessing | A right guess wins at once. "an elephant", "the bike" and plurals all count |
| The hint | Unlocks after 10 moves and can be used once. It never says the answer |
| Winning | Guess correctly within 20 moves. Your score for the game is **21 minus the moves you used** |
| Losing | Your 20th move passes without a right guess. The host then reveals the secret |
| Typing | A question or guess must be 2 to 200 characters |

### Controls

- Type in the box and press **Enter** (or the arrow button) to send.
- Switch between **Ask a question** and **Make a guess** above the box.
- **Reveal my hint** is on the right. It lights up once you have used 10 moves.
- The game is saved after every move. Close the browser whenever you like: **Play game** picks up where you stopped.
  **Start a fresh game** abandons the current one.
- **Leaderboard** ranks players by points, then wins. **My profile** lets you change your username or password, see your
  permanent game ID, open Settings or delete your account. The gear icon at the top also opens Settings.

### Your OpenAI key and what it costs

The game uses **your own** OpenAI key, and OpenAI charges **your** account for each answer. With `gpt-6-luna` (the
default) a full game of 19 model calls is estimated at about **$0.0005**, so 100 games cost about 5 cents (see
[submission/estimate.md](submission/estimate.md)). Get a key at
<https://platform.openai.com/api-keys>; you need a little prepaid credit on the account. The key never leaves your
computer except to go to OpenAI. After you save it, the game only ever shows it masked (the last four characters).

### Where your data lives

| | Windows | Linux |
|---|---|---|
| Settings (key, email) | `%APPDATA%\TwentyQuestions\settings.json` | `~/.config/twenty-questions/settings.json` (only you can read it) |
| Accounts, games, leaderboard | `%APPDATA%\TwentyQuestions\twenty.db` | `~/.config/twenty-questions/twenty.db` |

Installing a newer version keeps your data and settings.

### Uninstall

- **Windows:** Settings, then Apps, then *Twenty Questions*, then Uninstall. You will be asked *"Also remove my data?"*.
  The default is **No**.
- **Linux:** delete the AppImage file. To remove your data too, delete the folder `~/.config/twenty-questions`.

### Troubleshooting

| Problem | Try this |
|---|---|
| The page does not open | Look for the *Twenty Questions is running* window and click **Open the game**. You can also type the address it shows (for example `http://127.0.0.1:8401`) into your browser |
| "Key rejected", "no credit" or "does not know that model" | OpenAI refused the key (wrong, revoked or out of credit). The settings pop-up opens by itself. Paste a working key, press **Test key**, then **Save and play**. If your OpenAI project cannot use the default model, open **Advanced** and type one it can (for example `gpt-4.1-mini`) |
| Port in use | Another copy of the game is probably running, so close it. If something else uses port 8401, the game picks a free port and opens that one |
| I want to change my key | Click the gear icon at the top or **My profile**, then **Open settings** |
| Forgot password is not shown | Password reset is off until you add an email and app password in Settings. Without email, a forgotten password cannot be recovered |
| Linux: the AppImage does not start | Run it from a terminal to see the message. On some systems you need `sudo apt install libfuse2` (Ubuntu 22.04) or `libfuse2t64` (Ubuntu 24.04) |

## For developers

See [DEVELOPING.md](DEVELOPING.md) to run the game from source, test it, build the installers or contribute. See
[ARCHITECTURE.md](ARCHITECTURE.md) for how the page talks to the backend. The cost and speed report is in
[submission/](submission/).
