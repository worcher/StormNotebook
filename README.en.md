# Storm Notebook

[简体中文](README.md) · English · [User guide](docs/User-Guide.md) · [Contribute replays or help train the models](#help-train-the-next-model)

**Recognize familiar players during loading, press Ctrl + F7 to see the score in game, and find the moment that changed the match.**

Storm Notebook is a free, open-source Heroes of the Storm replay library and match analysis tool for 64-bit Windows 10 and 11. It runs locally. You don't need an account, and the app never uploads replays, chat or tags automatically.

**[Download Storm Notebook v1.2.5 for Windows x64](https://github.com/worcher/StormNotebook/releases/download/v1.2.5/StormNotebook-v1.2.5-windows-x64.zip)** · [Source with dependencies](https://github.com/worcher/StormNotebook/releases/download/v1.2.5/StormNotebook-v1.2.5-source.zip) · [Updates and migration](#updates-and-migration)

## What's new in v1.2.5

- Press **Ctrl + F7** to check team advantage, performance and core threat. Press again to hide the overlay. It closes automatically at match end.
- Open **Live Analysis → In-game overlay** and choose **Preview and drag** to adjust position, width and opacity. Once locked, the overlay lets clicks pass through to the game.
- The overlay and match brief share one native C# process. Keep Storm Notebook running and feel free to close the browser tabs.

## Run the bilingual version

Extract either ZIP to a writable folder and double-click **Start Storm Notebook.cmd**. Keep the console open. If your browser doesn't open, go to [Storm Notebook on this PC](http://127.0.0.1:18764/). Choose **English** or **简体中文** in the top right. Storm Notebook remembers your choice. Browser sources follow the language setting. Player names, tags and chat stay in their original language. The screenshots below use fictional players and sample scores.

**Running from source** works offline when the extracted folder contains `runtime`, `vendor` and `dotnet`. You can edit the source files in place. The original v1.2.2 source ZIP lacks these dependencies. If you see a missing `mpyq` error, extract a complete build to a new folder. See [the build instructions](CONTRIBUTING.md) if you want to recompile the native tools.

Select your replay folder, usually `Documents\Heroes of the Storm\Accounts`, and click **Start import**. If you have an older installation, [merge your existing library](#updates-and-migration) before scanning.

## In-game overlay and match brief

Under **Live Analysis**, automatic overlay display and the match brief hotkey are both off by default. Both work with streaming off.

- **In-game overlay** — Select **Show automatically during matches** to keep the scoreboard visible. Press **Ctrl + F7** to show or hide it for the current match. It closes at match end and follows your saved setting next match.
- **Match brief** — Select **Enable hotkey**, then press **Ctrl + F8** to see levels, heroes alive, estimated core threat and the five factors behind the current lead. The brief lets clicks through and disappears after **5 seconds** by default. Press again to refresh the data and restart the timer.

![Example match brief. Blue leads by 35 overall, while Red leads in lane pressure.](docs/brief.en.png)

Under **Live Analysis → Match brief**, click **Preview brief** to try it. You can set a duration of 3, 5 or 8 seconds. Upgrades and library imports retain the on/off setting and duration. If it's hidden in exclusive fullscreen, try borderless mode. Full desktop capture may include private windows.

## Review a match

**How can you win the Immortal and lose 46 seconds later?** In game two of [this Heroes Lounge match](https://heroeslounge.gg/match/view/27753), Blue took the Immortal at 22:45. At 22:55, Blue led by 67 on objectives, yet Red led by 45 overall. The event log shows four consecutive kills for Red before Blue secured the Immortal. At 22:55, all five Red heroes were alive against one Blue hero. Red won at 23:31.

Open **Match History → View → Analyze match**. You can review a match even if live analysis was off. Keep the original replay. Seeking in a review updates its own scoreboard independently of the live broadcast.

| Question | Where to look |
| --- | --- |
| When did we fall behind? | Scrub the timeline or click a kill or objective in **Event log**. |
| Why did an objective lead fail to translate into a win? | Compare level, structures, lanes, resources and objectives in **Frame details**. Check who was alive and when the rest would respawn. |
| What did we get out of a fight? | In **Opportunities**, compare expected and actual value at the start and end of a window. |
| Can we finish now? | **Core threat** estimates each team's chance of winning within the next **45 seconds**. Both estimates can be low. They do not need to add up to 100%. |

The timeline uses five-second samples. The game writes events in batches, so the latest score may lag behind the action. Analysis covers 15 battlegrounds. ARAM and training maps are currently unsupported. Treat scores as estimates.

## Stream with OBS or Bilibili Live

| Browser source | Size | What viewers see |
| --- | --- | --- |
| [Roster Overlay](http://127.0.0.1:18764/obs) | 1280 × 540 | A map-specific intro, names, current hero, favorite hero portraits and win rates. Personal tags, chat and replay paths stay private. |
| [Live Analysis](http://127.0.0.1:18764/situation/overlay) | Classic 352 × 240 · Minimal 352 × 40 | Choose **Overlay style** in Live Analysis. Classic is the default. Minimal shows advantage in one line, briefly highlighting performance and core threat changes before returning to advantage. Both use the same URL. |

Copy the URL from the corresponding page into a browser source on the same PC. Enable **Live Analysis** before the match for the small scoreboard. It starts off and remembers your choice. **Open analysis** shows the full timeline privately.

The recap defaults to 20 seconds and three charts. Upward movement in the advantage chart favors Blue and downward movement favors Red. Pick up to eight metrics, with three per page, or set the duration to zero to skip it. **Preview recap**, **Test full match** and **Preview roster** are visible on stream. Use **Clear** when you're done testing.

![Sample roster browser source on Blackheart's Bay](docs/broadcast.en.png)

## Keep track of players and parties

![Private pregame window with sample tags and encounter history](docs/pregame.en.png)

- **Roster Overlay** shows previous encounters on the loading screen. Drag the title bar or press **Alt + Shift + H** to toggle it. It hides after 30 seconds by default.
- **Players** lets you tag several people after a game and find them later by current name, alias, ID or tag.
- **Party Stats** compares exact parties, larger parties and games where you ended up on the same side.
- **Match History** shows both teams, heroes, parties and the text chat recorded in the original replay.

## Help train the next model

We're collecting recent **original `.StormReplay` files** to train and independently validate the advantage, opportunity value and core threat models. A five-versus-three lead might be enough to finish on one map and require a retreat on another. We'd like to find out where the estimates miss that difference.

- **Share games.** Quick Match, Storm League and tournament replays you have permission to share are welcome at any rank. One game helps. A consecutive set with wins and losses is especially useful. We particularly need Blackheart's Bay and Haunted Mines.
- **Flag a bad estimate.** Include the battleground, in-game timestamp and what you expected to happen.
- **Help with training.** We welcome contributors interested in feature extraction, checking map mechanics, training and independent evaluation. Email us with **Model training** in the subject and mention your area of interest.

Search `Documents\Heroes of the Storm\Accounts` for `*.StormReplay`. Send selected files, a ZIP or a private download link to **[worcherkun@gmail.com](mailto:worcherkun@gmail.com)** or **[916505179@qq.com](mailto:916505179@qq.com)**. You can also contact **QQ 916505179**.

Contributions are voluntary. Replays may contain names, account identifiers and text chat. Only send files you're authorized to share and agree to have used for training and validation. Keep files and download links out of public issues. Please keep your account directory, database, private tags and login details to yourself.

## Updates and migration

In v1.2.3, use **Replay Library → Check & update**. In v1.2.4 or later, open **Updates** in the sidebar to read release notes or select **Check & update** to check stable GitHub releases. Automatic updates are optional and off by default. Once installed, an update takes effect when you close the console and restart the original launcher.

For a manual upgrade, get the Windows ZIP from [GitHub Releases](https://github.com/worcher/StormNotebook/releases/latest) or the [Quark Drive mirror](https://pan.quark.cn/s/69faf75e49cb). Check the version and language support. The mirror may lag behind.

1. Extract into a new folder. Finish scans, save tags, close the editor and exit the old console.
2. Launch the new copy. Click **Merge old library** and select the folder containing the old launcher.
3. Check the preview and click **Confirm merge**. Storm Notebook first backs up the current database, then merges matches, tags and missing settings. It keeps the old library intact.

Keep the original replays separately. If the path changed, use **Replay Library → Save & scan**. Only use manual copying as a last resort with a fresh, empty installation. [Migration rules and recovery](docs/User-Guide.md#manual-updates-and-migration) cover both methods.

## Contributors

Thanks to [@0v0orange](https://github.com/0v0orange) for contributing the **in-game overlay** in [PR #1](https://github.com/worcher/StormNotebook/pull/1). Their suggestion to reuse the scoreboard renderer in [PR #3](https://github.com/worcher/StormNotebook/pull/3) also helped shape the new native overlay.

[User guide](docs/User-Guide.md) · [Build and packaging notes in Chinese](CONTRIBUTING.md) · [Third-party notices](THIRD_PARTY.md) · [MIT license](LICENSE)
