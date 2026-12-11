---
status: current
updated: 2026-12-09
owns: core/collab/repo/, components/collab_repo/, core/project_assets.py
tokens: 3.3k
purpose: Shared translation through a repository folder: share, join, get, send, review, publish
---
# Shared Translation

**Language:** English · [Українська](uk/14_Shared_Translation.md)

## What it is

Shared translation lets several people translate one project without a live host. It is a different mechanism from
the [rooms](13_Working_Together.md): rooms need one running Picoripi that the others connect to, and every edit
travels at once. Here everyone works alone and swaps changes through the repo folder (automatically, or by hand).

- The owner shares the project. Picoripi writes a **repo folder** and an **access package**.
- A member joins with the package and the repo folder, translates, and sends the changes.
- The owner reviews the changes, accepts or rejects each one, and publishes.
- Everyone gets the published texts with **Get Changes**.

Today the repo folder is a plain folder that both sides can reach (a shared disk, a cloud drive, a zip you send).
It has the same layout as the future public GitHub repository, so a GitHub transport can come later without
changing the files. Only the owner writes the shared texts. A member writes only their own file in `inbox`.

```mermaid
flowchart LR
    O[Owner: Share Project] --> R[(Repo folder)]
    O --> P[Access package, private]
    P --> M[Member: Join a Translation]
    M -->|Send My Changes| R
    R -->|To Review, Publish| O
    R -->|Get Changes| M
```

All commands are in **Tools → Shared Translation**. **Get Changes**, **Send My Changes** and **To Review…** are grey
until the open project is shared or joined.

## Owner: share a project

Open the project and choose **Tools → Shared Translation → Share Project…**.

| Field | Meaning |
|---|---|
| Your login | Your name in the member list. Letters A-Z, digits, `-` and `_`, 1 to 39 characters. It starts as your room name. |
| Repo folder | The folder that stands in for the repository. Empty, or one you shared before. |
| Translation repository, Patch repository 1, Patch repository 2 | Addresses of the future repositories. Free text; stored in `collab.json`. |
| Members | One row per person: **Login** and **Role**. The first row is you, the owner. **Add member**, **Remove member**. |
| Fonts and textures | One line when all is well: "All 31 fonts and textures are in the project." Otherwise a summary ("3 of 31 need attention") and a table of only the files with a problem: **outside the project**, **missing**, **differs from the game folder** or **is a link, not a file**. **Copy into the Project** copies the files that are not in the project into its source folder. **Update from the Game Folders** replaces the project's copies that differ from the game folders. **Find in Folder…** takes a folder where you keep the game's files (and, if you have one, a folder with the translated copies) and copies from there. |

Press **Create Package…** and choose a `.zip` name. Picoripi saves the project first; if the save fails, nothing is
written. Then it checks the repo folder. The folder must be empty (or missing), or already be a repo folder of this
project: the same owner and the same game text. A folder with other files, a folder inside the project, source or
translation folder, and a folder that holds one of them are refused. The check uses the game text, not a project id.

- A new repo folder gets revision 1 at once, without a question.
- A repo folder you shared before is published again when you changed the members or the addresses.
- If your project has texts that the repo folder does not have yet, Picoripi asks first: "The repo folder is at
  revision N. Your project has texts that are not published yet. Creating the package publishes revision N+1 first."
  Answer No and nothing is written.
- If nothing changed, nothing is published and the message says so.

The message says what was published. If the package cannot be made after the publish, the message says that the repo
folder was updated.

A project whose fonts and textures lie outside the project does not work for a member: the preview and the Fonts and
Textures tools find nothing. So the package holds only what is inside the project. Press **Copy into the Project**
first. Picoripi copies each file to the same relative path the plugin looks for, in the source folder, and the translated
copy to the same path in the translation folder. It never overwrites a file, and it does not read the archives. The
plugin names where the game's files are (a Wind Waker family project: the GameCube and Wii U folders next to
`family.json`). If the list still shows **missing**, use **Find in Folder…**. Picoripi never follows a link or a
junction in the game folders; a file behind one stays **missing**. A file in the project that is a link shows **is a
link, not a file**: copy the real file into the project, because a package does not carry links.
The project keeps its own copy of each file. If you go on editing the files in the game folders, the project's copy
becomes old and the members get the old font. The list then shows **differs from the game folder**. Press **Update
from the Game Folders**: Picoripi asks once, then replaces those files (and their translated copies) in the project.
Edits you made to the project's copies are lost. A file that is also a text block of the project (for example the disc
banner of Wind Waker) is never replaced, so your translation stays. A translated copy behind a link is shown as a link
and is not written. If one file cannot be replaced, Picoripi goes on with the others and lists the failed files.
Creating the package with files that are not inside, or that differ, asks one question and names both numbers. The
check runs when you press the button, so it does not depend on the list on the screen. The copied files are not
translation texts and add no blocks. The fonts folders of the project settings are copied to `fonts/dir` and
`fonts/orig` in the project folder. Picoripi refuses a package that no member could import: too many files or more than
4 GB.

**The package is private. Never publish it.** Give it only to your members. It holds the original text, because the
member needs it to translate.

| In the package | Not in the package |
|---|---|
| The source files and the current translation files | The project file (`.uiproj`) and `project_settings.json` |
| The fonts and text textures that are inside the project, and the fonts folders of the settings | AI keys, providers and external tools |
| The project glossary and the series glossaries it uses | Absolute paths, bookmarks, history, window state |
| A short list of display and check settings: tags, width limits, default font, block names | The tag aliases of the plugin (they would change the member's other projects) |
| The current shared texts, so the member starts equal to you | |

The repo folder never holds original text. A row you have not translated is stored as empty (`null`), not as the
original.

Your file names stay private. In a project that is one ROM or one file (not a folder), every row is named by a fixed
file part (the path inside the file, when the file holds inner files) and the number of its block, so two people with the
same game under different file names get the same rows.
A row is named by its source file, the number of its block in that file, and its row number. The name of a block
is only a label on the screen. You can rename a block without changing any row.
Repo folders and packages from an earlier build (format 1) are refused with one message; share the project again.

## Owner: review and publish

Choose **Tools → Shared Translation → To Review…**. The window reads every member's `inbox` file. It has three tabs.

**Changes.** One row per proposal.

| Column | Meaning |
|---|---|
| Row | Block and row number |
| Member | Who sent it. "approved by" if a moderator pre-approved it. |
| Status | "conflict" (the row is tinted) when your text changed since the member started |
| Yours now | Your text in the project |
| Proposal | The member's text |
| Problems | The checks of the editor's issue scan for the proposal (tags, width, line count and the plugin's other checks), "too long for the window" and "the window layout is not verified". Filled in slices for the rows that show; the project is not changed. |

- **Conflicts only** shows just the rows where your text and the member's start text differ.
- Double-click a row: the main editor jumps to it. Select a row to read the whole strings below the table.
- **Accept** puts the proposal into your project (one undo step). A row that changed in your project meanwhile is left
  alone and reported; the message counts only the rows that were written.
- **Reject…** asks for a reason. The member sees it at the next **Get Changes**.
- **Edit…** lets you change the text, then accepts it. The member's Get takes your text and counts it as "accepted with an edit" (not a conflict, not a rejection). The decision is kept only
  when the text was written; a row that changed meanwhile records nothing.
- A proposal that equals your text, or that you rejected before, is not listed. The status line counts both.

**Members.** Edit logins and roles. This tab is the owner's.

**Skipped.** Files and rows that were not read, each with a reason: not a member, a role that may not send, a wrong file,
a row that is not in this project, an original text that differs. Skipped data is never applied.

Accept and Reject change nothing in the repo folder. **Publish** writes the current project texts, the member list and
your rejections to the repo folder as a new revision, after a question. **Nothing is written to the repo folder until
you press Publish.** Publish saves the project first. Your rejections and approvals wait in `collab/decisions.json` in the
project folder until then. If the texts, the member list and the reviews equal the repo folder and you made no decision,
Publish says "Nothing new to publish." and leaves the repo folder as it is.

Only one shared-translation operation runs at a time. While one runs, the menu items and the window buttons are off; a
second request is refused with a message.

## Member: join, get and send

1. **Tools → Shared Translation → Join a Translation…** Fill in **Your login** (as the owner wrote it in the member
   list), **Package file**, **Repo folder** and **New project folder** (new or empty), then press **Join**. The project
   opens like any other. If the game's fonts or textures are not in the new project, the message names how many and
   the first few (ask the owner to copy them into the project and make a new package).
2. Translate as usual.
3. **Send My Changes** saves the project, then writes your changes to your file in the repo folder. It sends every row that differs from the
   shared text you last got, except texts the owner already rejected. The next Send replaces the file. With no changes,
   the message says "You have no changes to send." Observers cannot send.
4. **Get Changes** reads the published texts. Picoripi saves the project first. Rows you did not change take the shared
   text. A row that you and the owner changed differently opens the **Shared Translation Conflicts** window; each row shows
   its block name and number. Choose **Keep my text:** or **Take the shared text:** for each row. Cancel changes
   nothing. A row that changed while Get ran is left alone and offered again by the next Get; the message says so.
   If the project cannot be saved after the texts went in, the status bar says that the new base was not written.

The message after Get counts the rows taken, the conflicts kept and replaced (only rows that were written), and rows
skipped because they are not in your project. It also says how many of your changes the owner **accepted** (the shared text now equals yours) and
how many were **accepted with an edit** and how many were **rejected**, and it lists each rejected row with the owner's
reason. A row the owner accepted with **Edit…** takes the owner's text without a conflict window. A rejected text stays
in your project; change it and Send again.

Get is refused when the game text of your project differs from the shared one (a different dump).
Ask the owner for a new package.

### Automatic send and get

The menu has two switches, both on by default and remembered between runs:

- **Send Changes on Save.** About 3 seconds after every successful save of a shared project, a translator or moderator
  sends the changes quietly, as **Send My Changes** does, but without a message box and without saving again. The status
  bar says "Sent 3 changes." Nothing is shown when nothing changed. The owner and observers never send.
- **Get Changes Automatically (every 5 minutes).** One quiet check runs about 5 seconds after a shared project opens,
  then every 5 minutes (owner excluded). It is skipped while the project has unsaved changes, another shared-translation
  operation or a save runs, or a dialog is open; the next check tries again. New texts without conflicts are taken at once and
  the status bar says so. If a row would conflict, nothing is changed: the **Get** button shows "Get (conflicts)" and the
  status bar asks you to press it, which opens the usual conflict window.

Both run in the background and never write while Get is between its save and its new base, so a text just taken is never
sent as your own change.

A **Shared Translation toolbar** shows while the open project is shared: **Send**, **Get** and, for the owner and
moderators, **To Review (3)** with the number of proposals that wait. The owner's count is refreshed by the same 5-minute
check. A small label shows the time of the last send and the last revision you got.

## Roles

| Action | Owner | Moderator | Translator | Observer |
|---|---|---|---|---|
| Translate, Send My Changes | yes | yes | yes | no |
| Get Changes | yes | yes | yes | yes |
| Open To Review… | yes | yes (read and approve) | no | no |
| Approve a member's proposal | not needed (you decide) | yes | no | no |
| Accept, Reject…, Edit…, Publish, Members tab | yes | no | no | no |
| Share Project… | yes | no | no | no |

A moderator's **Approve** is a pre-approval: it travels with the moderator's next **Send My Changes** and shows as
"approved by" in the owner's list. The owner still decides.

## Try it on one computer

Use two data folders, so the owner and the member do not share settings. In PowerShell:

```powershell
# window 1: the owner
$env:PICORIPI_HOME = "D:\picoripi-owner-data"
python main.py

# window 2: the member
$env:PICORIPI_HOME = "D:\picoripi-member-data"
python main.py
```

Share from the owner, put the package and the repo folder where both can read them, and join from the member with a
new project folder. Use the same member login in both places.

## Limits

- The repo folder has to be reachable (a shared disk or a synced folder). There is no GitHub sign-in and no web page yet.
- Comments, votes and glossary proposals are not part of shared translation yet. Rooms still have comments.
- The glossary is copied into the member's project when the package is made. Later glossary changes do not follow.
- The list of rejections only grows. A moderator's approvals are sent again with every Send.
- A member's own ROM build for co-authors is a later stage.

<!-- wiki-nav -->
---

**Previous:** [Working Together and Progress](13_Working_Together.md) · [Back to the wiki index](README.md) · **Next:** [Picoripi Companion (Mobile PWA & Sync)](12_Picoripi_Companion.md)
