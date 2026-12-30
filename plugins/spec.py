"""The plugin contract, as data.

Everything the host touches on a plugin is listed here: the hooks of the
``GameRules`` object (``HOOKS``), the main-window attributes a plugin may use
(``MAIN_WINDOW_ATTRIBUTES``), the keys of ``config.json`` (``KNOWN_CONFIG_KEYS``,
``SESSION_KEYS``) and the sections of ``prompts.json`` (``PROMPT_SECTIONS``).

``plugins/validate.py`` checks a plugin against these tables; tests keep the
tables equal to what ``BaseGameRules`` defines and to what host code really
calls. A new hook is added to ``BaseGameRules`` *and* here.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional, Tuple


@dataclass(frozen=True)
class Hook:
    """One thing the host reads or calls on a ``GameRules`` object."""

    name: str
    summary: str
    # "method" is called; "attribute" is read (and, where the summary says so, written).
    kind: str = "method"
    # True: ``BaseGameRules`` defines it, so every plugin has it and the host
    # calls it without asking. False: the host looks for it first; a plugin
    # that does not need it leaves it out.
    on_base: bool = True
    # True: the base default is only a placeholder; a real plugin overrides it.
    required: bool = False
    # Arguments the validator calls the hook with. None: never called by the
    # validator (it reads files, the network or live widgets).
    call: Optional[Tuple[Any, ...]] = None
    # What the result must be: a type, a tuple of types, or None for "anything".
    returns: Any = None
    # The result may also be None.
    optional: bool = False


_LINE = "Hello, [PLAYER]!\nSecond line."
_STR_OR_NONE = dict(returns=str, optional=True)

# The hooks, grouped the way the contract page presents them.
HOOK_GROUPS: Tuple[Tuple[str, Tuple[Hook, ...]], ...] = (
    ('Files and text', (
        Hook("load_data_from_json_obj", "Turn a loaded file (parsed JSON, text or bytes) into (blocks, block_names).",
             required=True, call=([["a", "b"]],), returns=tuple),
        # Not called by the validator: a plugin may need the file it loaded first.
        Hook("save_data_to_json_obj", "Turn blocks back into what is written to the file.", required=True),
        Hook("get_display_name", "Game name shown in the UI.", required=True, call=(), returns=str),
        Hook("get_file_formats", "The files the game's text lives in: core.formats.FileFormat(extensions, mode, label) "
             "with mode json, text or bytes.", call=(), returns=list),
        Hook("includes_source_file", "Whether a source file (slash path relative to the source folder) becomes a "
             "block. A game keeps only the language it translates; the other files stay for the build and the "
             "reference columns. Default: True.", call=("a.txt",), returns=bool),
        Hook("parse_table", "Parse one game text table (the bytes of a source or translation file) into an object "
             "with texts() and build(texts). None: the file is not a table of this game. Default: None.",
             optional=True),
        Hook("family_plan", "Family of the game: the members (consoles or versions) a list of source folders holds, which links to which, and how each unit is read (core/family_projects/model.py). Gets the sources the user gave; the plugin recognises each by content. None: no family.", optional=True),
        Hook("export_runtime_state", "What the plugin learned while loading and needs again to save (plain JSON data).",
             call=()),
        Hook("restore_runtime_state", "Take back what export_runtime_state returned.", call=(None,)),
        Hook("reset_runtime_state", "Forget the loading state before a new file or project is loaded.", call=()),
        Hook("session_data_layout", "Version of the message rows the session holds, or None for no versioning. A "
             "session stamped with another version, or none, goes through migrate_session_snapshot before restore.",
             call=(), returns=int, optional=True),
        Hook("migrate_session_snapshot", "Map a session saved with another layout to the current rows: return it "
             "stamped with session_data_layout(), or without the stamp to refuse it. Default: unchanged.", call=None,
             returns=dict),
        Hook("set_load_role", "\"translation\" while the host parses a translation file, \"source\" after: a source "
             "file that also holds the translation returns the right language.", call=("source",)),
        Hook("prepare_save_context", "Called before save_data_to_json_obj for each project file, with a "
             "core.formats.SaveContext."),
        Hook("after_project_saved", "Called on the save worker after a project save wrote its files, with the project "
             "folder: a family game brings its other projects up to date. An error is logged, the save stands.",
             call=("",), optional=True),
        Hook("get_text_representation_for_editor", "Stored text of one subline as shown in the editor (tags to aliases).",
             call=(_LINE,), returns=str),
        Hook("get_text_representation_for_preview", "Stored string as shown in the preview list (newline marker, aliases).",
             call=(_LINE,), returns=str),
        Hook("convert_editor_text_to_data", "Editor text back to stored text (aliases to tags).", call=(_LINE,), returns=str),
        Hook("replace_tags_with_aliases", "Replace whole tags with their aliases.", call=(_LINE,), returns=str),
        Hook("replace_aliases_with_tags", "Replace whole aliases with their tags.", call=(_LINE,), returns=str),
        Hook("get_enter_char", "Text inserted by Enter.", call=(), returns=str),
        Hook("get_shift_enter_char", "Text inserted by Shift+Enter.", call=(), returns=str),
        Hook("get_ctrl_enter_char", "Text inserted by Ctrl+Enter.", call=(), returns=str),
        Hook("get_editor_page_size", "Lines per page in the editor.", call=(), returns=int),
        Hook("process_pasted_segment", "Adapt pasted text to the tags of the original: (text, status, message).",
             call=("pasted", _LINE, "[PLAYER]"), returns=tuple),
        Hook("prepare_preview_glyph_text", "Text for the bitmap-font preview: (clean_text, per-character colours or None).",
             call=(_LINE,), returns=tuple),
        Hook("get_custom_preview_widget", "A widget that draws the current text in the game's own viewer instead of the "
             "BFN preview; it gets refresh() after each change and shutdown() before deletion. None: the BFN preview.",
             call=None, optional=True),
        Hook("calculate_string_width_override", "Pixel width of a string when the game measures it its own way.",
             call=("text", {}, 6), returns=int, optional=True),
        Hook("line_widths", "Width of each line of a whole message in the game's window context (one number per "
             "line); None: each line is measured alone.", call=("text", {}), returns=list, optional=True),
        Hook("get_font_for_block", "Font override for a block: {'original_font_name', 'font_name'}.",
             call=(0,), returns=dict, optional=True),
        Hook("get_font_sources", "The game's bitmap fonts for the font editor: [{label, format (bfn, n64, g1t, "
             "g1n, bffnt, bcfnt, bffnt_wiiu, brfnt, qbf, gzf, bfotf, tmp_sdf, bmfont, mgs, mgs1, mgs1_hd, m2, nftr, cv_nds, ffta2, xf, "
             "g4font, vagrant, gba_tiles, cv_gba, retro_font, retro_font_gx, retro_font_gc, pgf, twewy, policenauts, texture_grid, zelda3, "
             "lunar, is_obd, dq9, jade, brfna, swf_font, rrr_errfont, eternal_darkness, fragile_dreams, fntg, mt_font, pmd_font, fe13_bfnt, laft, phyre_bmf, cop_fnt, jfnt, nlg_font, cells, ttf, mgs_nht, mof_font, pw_xpr, l5_fnt, ubiart_tfn, asw_jfnt, cfna, gen4_glyphs, layton_gfnt, layton_hd, layton_nftr), path, member, companion, font_map, params, preview}]; "
             "preview: the host measures widths and draws the bitmap preview with that font. "
             "Default: font_sources.json in the plugin folder.",
             call=(), returns=list),
        Hook("get_texture_sources", "The game's textures with text for the Textures window: [{label, kind, format (bti, tpl, tpl_ctr, "
             "bflim, ctpk, cgfx, dmp, ctxb (also CMB models), bntx, g1t, g4tx, imgc, j3d, gba, gtx, bfres, txtr, txtr_gx, gim, tim, tim2, "
             "policenauts_pak, vs_gim, vs_hf1, vs_rle, pcx, m2, is_tex, sh3_tex, jimg, nlg_tex, ubiart_tex, gmio, ztex, sh2tex, tga, pw_txp, dq9_spr, jade, jade_jtx, shpg, png, sotn_blocks, sotn_cmp, ffta2_efx, mt_tex, pmd_img, stex, mibl, wilay, ctxr, fr3, xenos, layton_bg, layton_ani, layton_arj, layton_cani, layton_gfsp, layton_limg, phyre, ctrt, l2d, bch, rtex, raw, tiles, "
             "tilemap), "
             "path, member, params}]. Default: texture_sources.json in the plugin folder.",
             call=(), returns=list),
        Hook("get_asset_search_roots", "Where the game's own files for the project (project folder given) can be found "
             "on this computer: [(source_root, translation_root or None)], laid out like the project's source folder. "
             "The project copies its fonts and textures from there. Default: none.",
             call=("",), returns=list),
    )),
    ('Problems and autofix', (
        Hook("get_problem_definitions", "Problem id -> {name, color, priority, description}.",
             required=True, call=(), returns=dict),
        Hook("get_short_problem_name", "Short label of a problem id.", call=("X",), returns=str),
        Hook("get_color_marker_definitions", "Manual colour markers: name -> description.", call=(), returns=dict),
        Hook("analyze_subline", "Problem ids found in one displayed subline.",
             call=("text", None, 0, 0, True, {}, 200, "text"), returns=set),
        Hook("autofix_data_string", "Fix one stored string: (new_text, changed).", call=("text", {}, 200), returns=tuple),
        Hook("get_spellcheck_ignore_pattern", "Regex of sequences the spellchecker skips (tags, control codes).",
             call=(), returns=str),
    )),
    ('Tags and editor', (
        Hook("get_default_tag_mappings", "Alias -> tag pairs offered by default.", call=(), returns=dict),
        Hook("get_force_alias_wrapping", "Force alias -> (open, close) tags for a name the game draws coloured.",
             call=(), returns=dict),
        Hook("get_dynamic_name_tags", "Tag -> name it stands for, used when matching against a script.",
             call=(), returns=dict),
        Hook("get_syntax_highlighting_rules", "List of (regex, QTextCharFormat) for the editor.", call=(), returns=list),
        Hook("get_legitimate_tags", "Tags that may appear in a translation.", call=(), returns=set),
        Hook("get_series_tag_map", "The control tags of the game with a kind each, so a translation carries across the games of a series "
             "(plugins/common/series_tags.py TagMap). None: exact text only.", call=(), optional=True),
        Hook("get_tag_tooltip", "Explanation shown for a tag.", call=("{tag}",), returns=str),
        Hook("get_problem_detail", "Detail for one problem of one string (block, string, problem id), shown under "
             "its name in the editor tooltip. Empty: no detail.", call=(0, 0, "X"), returns=str),
        Hook("get_tag_checker_handler", "Object that runs the plugin's tag-mismatch check, or None."),
        Hook("get_custom_context_tags", "Tags of the editor context menu: {'single_tags', 'wrap_tags'}.",
             call=(), returns=dict),
        Hook("save_custom_context_tags", "Store the context-menu tags."),
        Hook("get_context_menu_actions", "Extra editor context-menu actions.", call=(None, None), returns=list),
        Hook("get_plugin_actions", "Menu actions the plugin adds: dicts with name, text, handler, menu."),
        Hook("get_voice_clips", "Voice clips the plugin exports and replaces: dicts with id, title, disc (the .bin the "
             "original clip is read from). Empty: the game has none.", call=("project_dir",), returns=list),
        Hook("export_voice_clip", "Write one original voice clip to a WAV; returns its length in seconds.",
             returns=float),
        Hook("import_voice_clip", "Check a translated WAV against the clip's sectors and keep it in voice_dir; "
             "returns its length in seconds.", returns=float),
        Hook("apply_voice_clips", "Write every translated clip of voice_dir into a build .bin; returns how many.",
             returns=int),
        Hook("get_base_game_rules_class", "The base rules class (kept for old plugins).", call=()),
    )),
    ('Context for AI workflows', (
        Hook("get_capabilities", "Optional abilities, for the pipeline wizard: glossary_seed, external_lore, "
             "speaker_attribution, message_window_preview, strict_tags (an AI reply must keep every {tag} of the source).",
             call=(), returns=set),
        Hook("get_translation_context_for_string", "Game metadata of a string for AI prompts (window type, role, layout_class, …).",
             call=(0, 0), returns=dict),
        Hook("should_auto_match_story_context", "Whether a string takes part in automatic dialogue matching.",
             call=(0, 0), returns=bool),
        Hook("get_speaker_for_string", "Who speaks the line, when game data records it.", call=(0, 0), **_STR_OR_NONE),
        Hook("get_addressee_for_string", "Who the line is spoken to.", call=(0, 0), **_STR_OR_NONE),
        Hook("is_placeholder_speaker", "Whether a speaker identity is an internal id rather than a name.",
             call=("NPC_01",), returns=bool),
        Hook("get_glossary_seed_entries", "Glossary terms the game data names itself: dicts with term, description, …"),
        Hook("get_external_lore", "Background text about a term from an outside source (may use the network)."),
        Hook("get_external_reference_url", "Web page about a term.", call=("Term",), **_STR_OR_NONE),
        Hook("get_string_layout", "Layout of a string from game data: warn_width, max_width, font_file, lines_per_page.",
             call=(0, 0), returns=dict, optional=True),
        Hook("fit_text_to_window", "A translation re-wrapped with the game's own line and page breaks; None: the "
             "generic wrapping.", call=("text", 0, 0), **_STR_OR_NONE),
        Hook("get_reflow_rules", "What the re-wrap of finished translations (python -m mcp_server.reflow) may do with "
             "a string: a dict with skip_page, grow, hard_break, glue_left, keep_first_line, measure_as, page_break, "
             "line_prefix, warn_width; None: its lines are shown as typed.", call=(0, 0), returns=dict, optional=True),
        Hook("get_reflow_companions", "Project files of other editions that show the same words: re-wrapped lines must "
             "fit their windows too.", call=("",), returns=list),
        Hook("get_duplicate_context_for_string", "The context that decides whether a repeated text may share one "
             "translation; a dict replaces the window and the translation context in the duplicate key; None: the "
             "default key.", call=(0, 0), returns=dict, optional=True),
        Hook("get_text_fit_problems_for_string", "Layout problem ids that stop a text from fitting one place (a "
             "repeated translation, a memory row); empty: it fits.", call=(0, 0, "text"), returns=list),
        Hook("get_ai_flow_context_for_string", "Dialogue-flow note for one line in an AI prompt.",
             call=(0, 0), **_STR_OR_NONE),
        Hook("get_ai_flow_group_for_string", "Id of the line's conversation: lines that share it travel in one AI request.",
             call=(0, 0), **_STR_OR_NONE),
        Hook("get_ai_flow_overview", "Conversation outline for the lines of one AI request.", call=(0, [0]), **_STR_OR_NONE),
        Hook("get_scene_context_for_string", "Scene evidence for the Story Timeline: resource, actors, locations.",
             call=(0, 0), returns=dict),
        Hook("get_default_script_name", "Default file name of the game script.", call=(), **_STR_OR_NONE),
        Hook("parse_walkthrough_transcript", "Parse a walkthrough or script file into dialogue cues."),
    )),
    ('Block tree', (
        Hook("get_virtual_folders", "Plugin folders under a block in the block tree: nodes of title, rows and children; "
             "selecting one shows its rows. Gets text_of(string) for the current text of a string. Default: none.",
             call=None, returns=list),
    )),
    ('Message windows (capability message_window_preview)', (
        Hook("get_window_presets", "Window kinds the preview can be forced to show; None (first) follows the message.",
             call=(), returns=list),
        Hook("get_window_preset_label", "Short name of a preset for the bar under the preview.",
             call=(None,), returns=str),
        Hook("get_window_preset_labels", "Every label the preview bar may show.", call=(), returns=list),
        Hook("get_window_style_for_preset", "Window style to paint for a forced preset.",
             call=(None,), returns=dict, optional=True),
        Hook("get_window_frame", "The game's own window for a style: {'geometry', 'image'}.",
             call=({},), returns=dict, optional=True),
        Hook("get_window_item_icon", "Picture for the icon slot of an item window.", call=(0, 0)),
        Hook("get_window_text_offset_y", "Vertical shift of the first text line inside the window, in game pixels.",
             call=(100.0, 20.0, 22.0, 4, 2), returns=(int, float)),
        Hook("get_window_layout_groups", "Rows of the per-window limits table in Settings: (key, label, kinds).",
             call=(), returns=list),
        Hook("get_window_layouts_document", "Stored per-window limits: {'default': {...}, 'kinds': {...}}.",
             call=(), returns=dict, optional=True),
        Hook("save_window_layouts_document", "Store the per-window limits edited in Settings."),
    )),
    ('Reference translations', (
        Hook("supports_reference_patch", "Whether a reference translation can be loaded.", call=(), returns=bool),
        Hook("get_reference_language_label", "Label of the reference tab.", call=(), returns=str),
        Hook("load_reference_patch", "Read a reference translation: (block, string) -> text."),
        Hook("load_multi_reference", "Read reference translations in several languages."),
        Hook("default_reference_path", "Optional automatic reference source when no path was configured. Return "
             "metadata only without disk access; discovery uses the reference worker.", call=(), returns=str, optional=True),
        Hook("reference_worker_rules", "Returns (rules, window) for a reference parse on a worker thread, built on "
             "the window's thread. rules answers the parse and must not read the window's widgets or state that changes: "
             "a copy with the window state it needs, taken now. window is a copy with its own tag mapping that the parse "
             "fills (the host copies the new aliases into the editor's mapping on the window's thread), or None. "
             "Default None: the parse runs on the window's thread."),
        Hook("unpack_reference", "Unpack a picked reference file (a game image) into a project folder on a worker "
             "thread: progress(percent, text) and is_cancelled() are passed in. Returns the folder to store as the "
             "reference path, or None to use the path as it is.", call=None, returns=str, optional=True),
    )),
    ('Project Manager (worker thread: no widgets, no self.mw)', (
        Hook("get_source_roles", "Roles the project's source files can have: [{id, label}]. The first is the default. "
             "The host adds Base game, Update and DLC after them; DLC may repeat (dlc, dlc_2, ...).",
             call=(), returns=list),
        Hook("identify_source", "Recognise a file the user added, by its content: {role, platform} or None. "
             "An optional 'libraries': [\"oodle\"] lists the stored library paths its unpack loads.",
             call=None, returns=dict, optional=True),
        Hook("get_platforms", "Platforms the game ships on: [{id, label}]. Default: the ids under \"platforms\" in "
             "config.json, named from plugin_facts.PLATFORM_LABELS.", call=(), returns=list),
        Hook("get_supported_images", "Images the game opens: [{kind, id, region, note}] with kind disc, title, code, "
             "serial, name, unchecked or any (core/project_library/supported_images.py). Default: the "
             "\"supported_images\" list of config.json.", call=(), returns=list),
        Hook("unpack_sources", "Unpack the role files into an empty folder: progress(percent, text) and "
             "is_cancelled() are passed in. Returns the folder, or None to use the files as they are; a "
             "recognised game image is then used only when get_file_formats claims its extension.",
             call=None, returns=str, optional=True),
        Hook("get_source_subfolder", "Folder of the unpacked tree that is the project's source root, e.g. "
             "files/res/Msgus (slash path), or a list of such paths: the first that exists. Default: None, the whole "
             "unpacked folder.",
             call=(), returns=(str, list), optional=True),
        Hook("unpack_key_consoles", "Consoles whose key file the unpack reads: any of 3ds, switch, wii, oodle "
             "(the Oodle library path). The wizard "
             "asks for a key file only for an encrypted file of a listed console. Default: none.",
             call=(), returns=list, optional=True),
        Hook("get_build_targets", "What the game can build: [{id, label, platforms, kind}] with kind files, patch "
             "or layeredfs. Empty: the Build, Export and Run buttons stay off.", call=(), returns=list),
        Hook("build_target", "Write one build target into an empty output folder and return the result path. "
             "Gets source_dir, translation_dir, output_dir, progress and is_cancelled.", call=None, returns=str),
        Hook("project_icon", "A picture of the game for the Project Manager list (PNG or JPEG bytes) for the project folder, or None. Runs on the scan process. The user's icon.png wins.", call=None, returns=bytes, optional=True),
        Hook("classify_resource", "Kind of one source file in the Project Manager's file counts: text, font, texture or other. None keeps the extension rule. Gets the file path; runs on a worker and may read the file.", call=None, returns=str, optional=True),
    )),
    ('Looked for by the host (not on the base class)', (
        Hook("problem_analyzer", "Analyzer object: analyze_data_string(), registry.get_prefixed_id(). "
             "String context: the host sets _current_scan_block_idx and _current_scan_string_idx around each "
             "string analysis and restores the previous values after. The values are per thread: a thread "
             "sees only the values it set. Read them with getattr(..., None); "
             "they are None outside a string analysis. Do not keep them after the call.",
             kind="attribute", on_base=False),
        Hook("tag_manager", "Tag manager object (GenericTagManager or a subclass).", kind="attribute", on_base=False),
        Hook("problem_ids", "Namespace of the plugin's problem ids (None for a plugin without problem definitions).",
             kind="attribute"),
        Hook("PROBLEM_MISSING_ICON_SPACING", "Id of the 'missing space next to an icon' problem.",
             kind="attribute", on_base=False),
        Hook("replace_runtime_names_for_ai", "Replace runtime name escapes with names in AI prompt text.", on_base=False),
        Hook("msg_to_editor_text", "Text of one parsed message for the bitmap-font preview.", on_base=False),
        Hook("get_preview_window_style", "Message-window style of a string for the preview.", on_base=False),
        Hook("get_message_attributes", "Raw attributes of a message, for the preview.", on_base=False),
    )),
)

HOOKS: Tuple[Hook, ...] = tuple(hook for _title, hooks in HOOK_GROUPS for hook in hooks)

HOOK_NAMES = frozenset(hook.name for hook in HOOKS)

# Attributes of the main window (``self.mw``) that plugin code uses today. A
# plugin reaching for anything else gets a validator warning: it is leaning on
# a host internal that nothing promises to keep.
MAIN_WINDOW_ATTRIBUTES = frozenset({
    # data
    "data_store", "data", "string_metadata", "block_to_project_file_map", "project_manager", "data_processor",
    "current_game_rules", "settings_manager", "helper", "font_map", "all_font_maps", "icon_sequences",
    # settings values
    "default_tag_mappings", "context_menu_tags", "display_name", "EDITOR_PLAYER_TAG", "ORIGINAL_PLAYER_TAG",
    "game_dialog_max_width_pixels", "line_width_warning_threshold_pixels", "lines_per_page",
    "use_per_window_layouts", "autofix_enabled", "detection_enabled", "align_sentences_to_original_pages",
    "prevent_empty_lines_in_autofix", "newline_display_symbol", "show_multiple_spaces_as_dots",
    "newline_color_rgba", "newline_bold", "newline_italic", "newline_underline",
    "tag_color_rgba", "tag_bold", "tag_italic", "tag_underline", "game_dump_root", "zelda_game_root",
    # widgets and handlers
    "original_text_edit", "edited_text_edit", "preview_text_edit", "block_list_widget",
    "plugin_handler", "translation_handler", "list_selection_handler",
    # manual_3ds asks for a block's problems again when its background page render is done
    "issue_scan_handler",
})

# Keys that describe one user's session or project. The application stores them
# in ``project_settings.json``; in a plugin's ``config.json`` they are leftovers
# of a development run and are rejected.
SESSION_KEYS = frozenset({
    "original_file_path", "edited_file_path", "last_selected_block_index", "last_selected_string_index",
    "last_cursor_position_in_edited", "last_edited_text_edit_scroll_value_v", "last_edited_text_edit_scroll_value_h",
    "last_preview_text_edit_scroll_value_v", "last_original_text_edit_scroll_value_v",
    "last_original_text_edit_scroll_value_h", "search_history", "string_metadata", "reference_patch_path",
    "mempalace_hierarchy_project_path", "mempalace_hierarchy_project_hash", "mempalace_hierarchy_project_version",
})

# Keys a plugin's ``config.json`` may set (defaults for a new project).
KNOWN_CONFIG_KEYS = frozenset({
    "display_name", "platforms", "default_tag_mappings", "block_names", "block_color_markers", "context_menu_tags",
    "default_font_file", "fonts_dir_path", "orig_fonts_dir_path",
    "game_dialog_max_width_pixels", "line_width_warning_threshold_pixels", "lines_per_page",
    "use_per_window_layouts", "is_directory_mode", "auto_generate_translation_path",
    "preview_wrap_lines", "editors_wrap_lines", "show_multiple_spaces_as_dots", "space_dot_color_hex",
    "newline_display_symbol", "newline_css", "newline_color_rgba", "newline_bold", "newline_italic",
    "newline_underline", "tag_css", "bracket_tag_color_hex", "tag_color_rgba", "tag_bold", "tag_italic",
    "tag_underline", "autofix_enabled", "detection_enabled", "align_sentences_to_original_pages",
    "prevent_empty_lines_in_autofix", "translation_config", "supported_images",
    # message box facts, one named window each (plugins/common/message_window.py, BoxFacts.load)
    "message_window", "dialogue_window", "dialogue_xy", "dialogue_oras", "language_xy", "language_oras",
    "dialogue_gti", "dialogue_psmd",
    # read by the plugin itself, not by the host
    "CONTROL_CODES", "PROBLEM_DEFINITIONS", "dialogue_box", "speech_bubble", "hud_message",
})

# Sections of ``translation_prompts/prompts.json``. A plugin file may hold any
# subset; the rest comes from ``plugins/common/defaults/prompts.json``.
PROMPT_SECTIONS = ("translation", "glossary", "glossary_occurrence_update", "mempalace")


def render_markdown() -> str:
    """``docs/PLUGIN_CONTRACT.md``: this module as a page for people."""
    lines = [
        "# Plugin contract",
        "",
        "<!-- Generated by `python -m plugins.spec --write`. Do not edit: change plugins/spec.py and regenerate. -->",
        "",
        "Everything the application reads or calls on a plugin. The guide that explains how to use it is",
        "[docs/wiki/3_Plugin_Developer_Guide.md](wiki/3_Plugin_Developer_Guide.md); check a plugin against this",
        "contract with `python -m plugins.validate <name>`.",
        "",
        "A plugin is a folder under `plugins/` with a `config.json` (at least `display_name`) and a `rules.py`",
        "that defines `class GameRules(BaseGameRules)`. Every hook below has a working default on",
        "`BaseGameRules` unless the table says the host looks for it.",
        "",
        "- **required** — the default is only a placeholder; a real plugin overrides it.",
        "- **looked for** — not on the base class; the host uses it only when the plugin defines it.",
        "- **attribute** — read as a value, not called.",
        "",
    ]
    for title, hooks in HOOK_GROUPS:
        lines += [f"## {title}", "", "| Hook | What it is for | Notes |", "|---|---|---|"]
        for hook in hooks:
            notes = [note for note, applies in (
                ("required", hook.required),
                ("looked for", not hook.on_base),
                ("attribute", hook.kind != "method"),
            ) if applies]
            summary = hook.summary.replace("|", "\\|")
            lines.append(f"| `{hook.name}` | {summary} | {', '.join(notes)} |")
        lines.append("")
    lines += [
        "## Main-window attributes a plugin may use",
        "",
        "`self.mw` is the main window. These are the attributes plugin code relies on today; the validator",
        "warns about any other.",
        "",
        ", ".join(f"`{name}`" for name in sorted(MAIN_WINDOW_ATTRIBUTES, key=str.lower)),
        "",
        "## Keys of `config.json`",
        "",
        "Defaults for a new project:",
        "",
        ", ".join(f"`{name}`" for name in sorted(KNOWN_CONFIG_KEYS, key=str.lower)),
        "",
        "Refused in a plugin's `config.json` (they describe one session or project and are stored in",
        "`project_settings.json`):",
        "",
        ", ".join(f"`{name}`" for name in sorted(SESSION_KEYS)),
        "",
        "## Sections of `translation_prompts/prompts.json`",
        "",
        ", ".join(f"`{name}`" for name in PROMPT_SECTIONS),
        "",
        "A plugin file may hold any subset; the rest is merged in key by key from",
        "`plugins/common/defaults/prompts.json`.",
        "",
    ]
    return "\n".join(lines)


def main(argv) -> int:
    """``--md`` prints the contract page; ``--write`` stores it as docs/PLUGIN_CONTRACT.md."""
    from pathlib import Path

    if "--write" in argv:
        target = Path(__file__).resolve().parents[1] / "docs" / "PLUGIN_CONTRACT.md"
        target.write_text(render_markdown(), encoding="utf-8", newline="\n")
        print(target)
        return 0
    if "--md" in argv:
        import sys
        sys.stdout.buffer.write(render_markdown().encode("utf-8"))
        return 0
    print("usage: python -m plugins.spec --md | --write")
    return 1


if __name__ == "__main__":
    import sys
    sys.exit(main(sys.argv[1:]))

