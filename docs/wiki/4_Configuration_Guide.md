---
status: current
updated: 2026-10-25
owns: ui/settings
tokens: 5.8k
purpose: Map of every Settings tab and control, defaults, restart needs, and where each value is stored
---
# Configuration

**Language:** English · [Українська](uk/4_Configuration_Guide.md)

This page is the map of **Settings** (`Ctrl+P`). It lists every tab, each control, its default, and whether a restart is needed. It also shows which file keeps each value, and how the data folder works.

## How the dialog works

- **OK** applies the changes and saves them. **Cancel** discards them.
- The **Project** tab appears only while a project is open.
- Most controls apply at once after **OK**. Exceptions: the **Console keys** tab applies each change at once, without **OK**.
- A restart is needed for **Theme**, **Active Game Plugin** and **Default Font for Project**. Picoripi restarts itself after **OK** when you change one of them.
- The **Data folder** and the interface **Language** need a restart that you start yourself. The table column "Restart" shows **Yes** for these.
- Settings do not reset on their own. See [Reset to defaults](#reset-to-defaults).

## Global

| Control | What it does | Default | Restart |
|---|---|---|---|
| Theme (requires restart) | Auto, Light or Dark colours. | Auto | Yes, auto |
| Active Game Plugin | The game plugin Picoripi loads. Lists the plugins it finds. | `zelda_mc` | Yes, auto |
| Application Font Size | Font size of the program. Range 6 to 24. | System font size | No |
| Tooltip Font Size | Font size of tooltips. Range 6 to 32. | 11 | No |
| Wiimms ISO Tool (wit.exe) Path | Optional `wit.exe`, used to read GameCube and Wii ISO messages. Empty means PATH or automatic search. | Empty | No |
| Show special spaces as dots | Draws repeated or special spaces as dots in the editor. | On | No |
| Space Dot Color | Colour of those dots. | `#BBBBBB` | No |
| Restore unsaved session on startup | Keeps a copy of unsaved text in `settings.json` and loads it at start. Off means that copy is not written. | Off | No |
| Show prompt editor before AI requests | Opens the prompt editor before each AI request. | On | No |
| Enable Live Preview | Shows the game-style preview under the editor. Same as **View → Preview**. | On | No |
| Enable Real-Time Warning Scan | Checks lines for problems while you type. Off reduces lag. | On | No |
| Enable Glossary System | Turns the glossary features on. Off reduces lag. | On | No |
| Show archive size warnings | Warns when a packed archive is larger than the original. | On | No |
| Auto-Sleep Idle Delay (minutes) | Idle time, 1 to 60 minutes, before the computer sleeps after a finished task. | 5 | No |
| Data folder: **Data location…** | Shows the data folder. Moves the data to another folder (copies it). See [Data folder](#the-data-folder). | Next to the program (`data`) | Yes, you restart |

## Tools

**Project → Tools** (only with a project open). Add, edit or remove script buttons shown on the main toolbar. Each row has a badge, a name and a script path. Badges support short text and emoji. An empty list is allowed. The tools belong to the open project: they are saved with the project and apply after **OK**.

- Right-click the main toolbar and choose **Add tool…** to open this tab with a new empty row.
- **+ Add tool** adds a row. Enter a name and paste a path, or select the script with **Browse**.
- Click the row's icon to open **Edit Tool Icon**. Enter up to eight Unicode characters (a combined emoji can use several) and check the preview. Examples: `B1`, `▶️`, `🔧`.
- **Remove** deletes the row. **Cancel** discards edits. **OK** refreshes the toolbar without a restart.
- The previous single-script setting becomes the first tool automatically. Removing all tools keeps the list empty after restart.

## Project

Open a project first. The tab has eight sub-tabs.

### File Paths

| Control | What it does | Default | Restart |
|---|---|---|---|
| Directory Mode (Load from folder) | Loads all files of a folder instead of one file. | Off | No |
| Auto-generate translation path | Builds the translation path from the original path. The translation field is then read-only. | Off | No |
| Original File Path / Directory Path | The source files. The label changes with Directory Mode. | The project's source path | No |
| Changes File Path / Directory Path | The translation files. | The project's translation path | No |
| Original Fonts Directory Path | Folder with the original game fonts. | Empty | No |
| Fonts Directory Path | Folder with your translated fonts. Added to the font list. | Empty | No |
| Reference Translation / ROM Path | A reference translation folder, an unpacked ROM folder, or a disc image (`.iso`, `.rvz`). Shown next to your translation. | Empty | No |

### Display

| Control | What it does | Default | Restart |
|---|---|---|---|
| Default Font for Project | Font used for the whole project. | None | Yes, auto |
| Wrap lines in preview panel | Wraps long lines in the preview. | On | No |
| Wrap lines in editor panels | Wraps long lines in the editor. | Off | No |
| Newline Symbol | Character that shows a line break. | `↵` | No |
| Newline Symbol Style | Colour, bold, italic and underline of the newline symbol. | `#A020F0`, bold | No |
| Tag Style | Colour, bold, italic and underline of tags. | `#FF8C00`, bold | No |

### Rules

| Control | What it does | Default | Restart |
|---|---|---|---|
| Game Dialog Max Width (px) | The hard limit. A wider line is an error. | 300 | No |
| Editor Line Width Warning (px) | The point where the editor marks a line as too wide. | 280 | No |
| Show guideline | Draws the width limit in the editor. | On | No |
| Lines Per Page | Lines that one game window holds. Auto-fix uses it. | 4 | No |
| Window limit mode | Only for plugins with several window types. **Shared for all windows** uses one set of limits. **Separate by window type** uses a table with **Warning**, **Maximum** and **Lines** for each type. | Separate by window type | No |

Changing a rule starts a rescan of all lines. Warning cannot be larger than Maximum in the window table.

### Context Tags

Two tables: **Single Tags (RMB without selection)** and **Wrap Tags (RMB with selection)**. Each row has a display text and the tag. A wrap row has an opening and a closing tag. Use **Add Row**, **Remove Row** and **Filter Tags**. The rows feed the right-click menu in the editor.

- Default: empty.
- Changes take effect after **OK**.

### Tag Aliases

A table with **Alias** and **Original Tag**. An alias gives a raw game tag a readable name. Use **Add Alias**, **Remove Alias** and **Filter Aliases**.

- Default: the aliases of the plugin (its `config.json`).
- Saved in the plugin's user folder as `aliases.json`.
- After you edit the plugin file by hand, use **File → Reload Tag Mappings from Settings**.

### Font Map

A table with **Character / Sequence** and **Width (pixels)**. The widths feed the line-width warnings. Use **Add Character**, **Remove Character** and **Filter Characters**.

- Default: the plugin's font map. A character that is not in the table counts as 8 pixels.
- Saved in the plugin's user folder as `font_map.json`. Picoripi never changes the plugin's own file.

### Detection

One checkbox for each problem type the plugin checks. Each box shows the problem colour and a tooltip.

- Default: all on.
- Turn a check off to stop it from marking lines.

### Auto-fix

| Control | What it does | Default | Restart |
|---|---|---|---|
| Align sentences to original page layout | Matches sentence breaks to the original pages. | Off | No |
| Prevent adding empty padding lines during pagination | No empty lines at the end of a page to fill space. | Off | No |
| One box per problem type | Lets Auto-fix change that problem type. | All off | No |

## Spelling

| Control | What it does | Default | Restart |
|---|---|---|---|
| Enable spell checking | Turns spell check on in the editor. | Off | No |
| Dictionary Language | Language of the dictionary. Lists the dictionaries you have. | `uk` | No |
| Manage Dictionaries... | Downloads or removes dictionaries. Shows the words you added with **Add to Dictionary**. | Not applicable | No |

## AI Translation

| Control | What it does | Default | Restart |
|---|---|---|---|
| Target Language | Language the AI writes. Free text. | Ukrainian | No |
| Active Provider | **Disabled**, **OpenAI Compatible**, **Anthropic**, **Ollama Chat**, **Gemini** or **Perplexity**. | Disabled | No |
| Test Provider | Sends one small request. Shows the result. | Not applicable | No |
| Preset and **New Preset** / **Save Preset** / **Delete Preset** | Stores the provider and its settings under a name. **Default** cannot be overwritten or deleted. | Default | No |
| Parallel Requests | Requests sent at once during batch translation. Range 1 to 16. | 6 | No |
| Offer sentences translated in other games of the series | Offers matching sentences from other games of the series. | Off | No |
| Safe matches start ticked | Ticks the safe matches in that offer list. | On | No |
| **Edit Prompts JSON** | Opens the prompt templates in your editor. | Not applicable | No |

Each provider has its own fields:

| Provider | Fields and defaults |
|---|---|
| OpenAI Compatible | API Key, API Key Env Var (`OPENAI_API_KEY`), Endpoint, Model (`gpt-4o-mini`), Temperature 0.0, Max Output Tokens 0 (provider default), Request Timeout 60 s |
| Anthropic | API Key, API Key Env Var (empty), Endpoint (`https://api.anthropic.com/v1`), Model (`claude-sonnet-5-5`), Max Output Tokens 0 (16000), Request Timeout 300 s |
| Ollama Chat | Base URL (`http://localhost:11434`), Model (`llama3`), Temperature 0.0, Request Timeout 120 s, Keep Alive (empty) |
| Gemini | Base URL (empty = Google API), API Key (optional for a local proxy), Model (`gemini-3.7-flash`), Temperature 0.0, Request Timeout 120 s |
| Perplexity | API Key, Base URL, Model, Temperature, Max Output Tokens, Request Timeout. The fields show their hints; no default value is set in the code |

Keys stay in these fields or in `.env`. Do not put keys in a project you share. See [AI Translation](11_AI_Translation.md).

## AI Glossary

| Control | What it does | Default |
|---|---|---|
| Provider | Provider for glossary building. Same list as AI Translation. | OpenAI Compatible |
| API Key | Key for this provider. | Empty |
| Use API key from AI Translation | Reuses the key of the AI Translation provider. | Off |
| Model | Model name. | `gpt-4o` |
| Text Chunk Size | Characters of game text per request. | 8000 |
| Parallel Requests | Glossary requests at once. Match this to the number of accounts a proxy rotates. | 6 |
| Retry Delay | Seconds before a failed entry is retried. A `Retry-After` from the server wins. | 60 s |

Restart: no.

## Image AI

The image model that **Send to Image AI...** in the Textures window uses ([Fonts and textures](Fonts_and_Textures.md)).

| Control | What it does | Default |
|---|---|---|
| Provider | **OpenAI (API key)**: OpenAI image edits. **Local CLI agent**: an agent program on this computer (Codex, Claude Code, Gemini CLI, Hermes or any other command) edits the texture. | OpenAI |
| Agent command | The command for **Local CLI agent**. The list fills it for Codex, Claude Code, Gemini CLI or Hermes; you can type any other command. It runs in a temporary folder and gets the task on standard input. `{input}` is the texture PNG, `{output}` is the PNG the agent must write, `{prompt_file}` is the task as a file. The program must be on PATH; the CLI of the Codex desktop app is also found in its own folder. | Empty |
| Model | Image model name. `gpt-image-2` has no transparent background. | `gpt-image-1.5` |
| Endpoint | Base URL of the API. | `https://api.openai.com/v1` |
| Use API key from AI Translation | Takes the key of the OpenAI Compatible provider of AI Translation. | On |
| API Key Env Var | Environment variable with the key, used when the AI Translation key is off or empty. The key itself is not saved. | `OPENAI_API_KEY` |
| Default prompt | The prompt the dialog starts with. | Translate all text into Ukrainian, keep the style |
| Output size rule | **Fit** keeps the texture's shape and pads it with transparency on the model's canvas; **Stretch** stretches it over the canvas. The answer is scaled back to the texture size. | Fit |
| Request Timeout | Seconds to wait for the answer (for an agent: until it ends). | 180 s |

Restart: no.

## Companion

| Control | What it does | Default |
|---|---|---|
| Server URL | Address of the Companion server, for example `http://192.168.1.100:8000`. | Empty |
| API Token / PIN | Token or PIN set on the server. Shown as dots. | `picoripi` |
| Test Connection | Checks that the server answers and accepts the token. | Not applicable |
| Automatically sync on project open and close | Pulls reviewed terms on open and pushes changes on save or close. | On |

Restart: no. See [Picoripi Companion](12_Picoripi_Companion.md).

## Console keys

Some game files are encrypted. Picoripi needs the key file of the console to read them. This section explains
every key file. Other pages link here.

### Key files by console

| Console | Key file | Also beside it | Needed for |
|---|---|---|---|
| Nintendo 3DS | `aes_keys.txt` | `boot9.bin`, and `seeddb.bin` for some titles | Encrypted 3DS game files |
| Nintendo Switch | `prod.keys` | Nothing | Encrypted Switch files (NSP, NSZ): base game, update, DLC |
| Wii | `keys.bin` | Nothing | Encrypted Wii disc images |

The Oodle library and the PlayStation BIOS are not key files. They have their own rows, below.

### Get the key files from the default source

The default source is the `bios/Nintendo` folder of the [Abdess/retrobios](https://github.com/Abdess/retrobios)
repository, at one fixed commit. Picoripi ships no keys. Picoripi offers the default source when a game needs a
key file.

1. In the wizard, the file shows **Needs the key file**.
2. Press **Get keys from the default source**. Or press **Add the key file for ...** to choose your own file.
3. Read the consent dialog. It names the address and the folder. The source is a third-party project, not Picoripi.
   Press **Download**.
4. Picoripi checks the files and keeps their path. The status shows **Ready**.

If you pressed **Create project**, the project opens when the download ends.

```mermaid
flowchart TD
    A[Wizard: a file is encrypted] --> B{Key file already set?}
    B -- Yes --> U[Unpack the game]
    B -- No --> C{Default source allowed?}
    C -- No --> F[Choose your own key file]
    C -- Yes --> D[Get keys from the default source]
    D --> E{Consent dialog: Download?}
    E -- Cancel --> F
    E -- Download --> G[Download the files]
    G --> H{Files match the record?}
    H -- No --> X[Show the error. Keep nothing] --> F
    H -- Yes --> S[Store the path in Console keys]
    F --> S
    S --> U
```

You are responsible for the legal status of these keys in your country.

### Your own key file wins

- A key file you choose with **Browse...** stays in use. The default source does not replace it.
- A download skips every console that has your own key file.
- To use the source for one console, click **Clear** for that console. Then get the keys again.

### Change or turn off the default source

Open **Settings → Console keys**, group **Default source for key files**.

- **Allow downloads from a source.** Clear it to turn downloads off. The wizard then shows no download button.
- **Source folder.** Type another `https://` or `http://` address with the same folder layout. The button then reads
  **Get keys from the source you set**. **Use the default source** restores the default.
- **Download again.** Shows after the first download. It replaces the files that an earlier download put in place.
  Your own key files stay.
- **Cancel download.** Stops a running download. Picoripi keeps no partial file.

### Checks

- **Default source.** Each file must match the size and SHA-256 that the repository publishes for the fixed commit.
  A file that does not match is not kept.
- **Other source.** Picoripi has no record for it. It checks only that the key file has the right format.
- A new default commit ships in a new Picoripi version.

### Offline

- Picoripi starts and works without a connection. It downloads nothing at start.
- Without a connection, a download fails. Choose a key file you already have: click **Browse...** in
  **Console keys**, or press **Add the key file for ...** in the wizard.

### Where the files go

- Downloaded files go to `key_source\<console>\` in the data folder. For 3DS, `aes_keys.txt`, `boot9.bin` and
  `seeddb.bin` share one folder.
- Picoripi stores only the path of each key file. Key contents never go into a project, a shared package, a Work
  Together room or a log.

### Settings rows

One row for each console. Each row shows the stored path, its state, **Browse...** and **Clear**.

| Row | The file | Default |
|---|---|---|
| 3DS | The 3DS key file (for example `aes_keys.txt`) | Not set |
| Switch | The Switch key file (`prod.keys`) | Not set |
| Wii | The Wii key file (`keys.bin`) | Not set |
| Oodle | The Oodle library (a DLL). Not a key file. | Not set |
| PlayStation BIOS | The BIOS file. Its font table gives the menu lines of one game. No BIOS data is shipped. | Not set |

- The state shows **File found** or **File not found**.
- To set a key file before you start, use **Browse...** here. The path then serves every project of that console.
- If you move or delete a key file, the wizard asks for it again.
- The Oodle path is read in this order: this row, then the environment variable `PICORIPI_OODLE_DLL`, then a search of known folders.
- Changes apply at once. Restart: no.

## Logging

| Control | What it does | Default |
|---|---|---|
| Enable Console Logging | Writes log lines to the console window. | On |
| Enable File Logging | Writes log lines to the log file. | On |
| Log AI Traffic to File (`ai_traffic.log`) | Writes each AI request and response as one JSON line. Rolls over to `ai_traffic.log.1` at 8 MB. | Off |
| Log File Path | The log file. Empty means `app_debug.txt` next to the program. The environment variable `PICORIPI_LOG_FILE` changes the default. | Empty |
| Log Event Categories | Eight boxes: general, lifecycle, file_ops, settings, ui_action, ai, scanner, plugins. Unchecked categories are not logged. | All on |

Restart: no.

---

## Where values are stored

| Values | File | Folder |
|---|---|---|
| Global, Spelling, AI defaults and presets, AI Glossary, Logging, Companion, last plugin, interface language | `settings.json` | Data folder |
| Project tab values, project AI settings | `project_settings.json` | Project folder |
| Project name, plugin, source and translation paths, bookmarks | `project.uiproj` | Project folder |
| Tag aliases, font map, window limits | `aliases.json`, `font_map.json`, `window_layouts.json` | Data folder, `plugins/<plugin>/` |
| Console key paths | `console_keys.json` | Data folder |
| Default key source settings and downloaded key files | `key_source.json`, `key_source/` | Data folder |
| Project list, groups, emulator commands | `project_manager.json` | Data folder |
| Unsaved edits of a project | `.picoripi_session` | Project folder |
| Event log | `app_debug.txt` (or your log path); `ai_traffic.log` | Program folder; data folder |
| The parsed spellchecker dictionary (~36 MB per language), so a later start does not parse the `.dic`/`.aff` again; made again when the dictionary changes; safe to delete | `cache/spellchecker/` | Data folder |

Do not commit `settings.json`, `project_settings.json`, `.env`, `console_keys.json` or any API key. The data folder has a `.gitignore` that hides it from Git.

## The data folder

The data folder holds your settings, the project list, glossaries, plugin data and caches. Picoripi never chooses it for you. You confirm it at the first start.

- The suggested folder is `data`, next to the program. Move the program folder and the data moves with it.
- You can choose any other folder. You can also keep using the old profile folder `~/.picoripi`. Copying old data is optional. The old folder is never changed or deleted.
- To move the data: **Settings → Global → Data location…**. Picoripi copies the data to the new folder. Restart Picoripi to use it.

Two overrides exist. They win over the choice you made in the dialog.

| Name | Type | Effect |
|---|---|---|
| `PICORIPI_HOME` | Environment variable | Names the data folder. |
| `picoripi_home.json` | File next to the program | Stores the chosen data folder. The first-start dialog writes it. A relative path is kept when the folder is inside the program folder. |

```mermaid
flowchart TD
  A{PICORIPI_HOME set?} -->|yes| U[Use that folder]
  A -->|no| B{picoripi_home.json valid?}
  B -->|yes| U
  B -->|no| C[Ask the user at first start]
  C --> D[User confirms a folder]
  D --> W[Write picoripi_home.json]
  W --> U
```

## Environment variables and .env

Picoripi reads a file named `.env` in the program folder at start. It uses the `python-dotenv` package. Values that are already set in the system environment are kept.

| Name | Used for |
|---|---|
| `OPENAI_API_KEY` | Default key of OpenAI Compatible (its **API Key Env Var** field). |
| `GEMINI_API_KEY` | Default key of Gemini. |
| `PICORIPI_HOME` | Data folder (see above). |
| `PICORIPI_LOG_FILE` | Default log file path. |
| `PICORIPI_OODLE_DLL` | Oodle library path, used when the Oodle row is empty. |

The provider fields hold the name of the variable, not the key. Keep the keys in `.env` or in the fields, never in a shared file.

## Reset to defaults

Settings has no reset button. Two ways exist:

1. Set each value back by hand in the tabs above and press **OK**.
2. Close Picoripi. Open `settings.json` in the data folder and delete one key. Picoripi uses the default for a missing key at the next start.

Make a copy of `settings.json` first. Deleting a key like `translation_ai` or `glossary_ai` also removes the API keys stored there.

<!-- wiki-nav -->
---

**Previous:** [Keyboard shortcuts](Hotkeys.md) · [Back to the wiki index](README.md) · **Next:** [Supported games](Supported_Games.md)
