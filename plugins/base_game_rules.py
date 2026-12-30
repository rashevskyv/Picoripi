"""BaseGameRules: every hook a game plugin may implement; the list is in plugins/spec.py."""
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
from PyQt6.QtGui import QTextCharFormat
import json
import re
from utils.logging_utils import log_debug

class BaseGameRules:
    """
    Base class for game-specific rules.
    Supports the 'Kruptar' format: strings delimited by {END} + empty line.
    """

    # -- what a plugin declares instead of writing wiring code -----------------
    # Give ``problem_definitions`` (and ``problem_prefix``) and the base builds
    # the tag manager, the problem analyzer and the text fixer, and answers the
    # hooks that only pass a call on to them. A plugin without problem
    # definitions gets none of this and every hook keeps its plain default.
    problem_definitions: Dict[str, Dict[str, Any]] = {}
    problem_prefix: str = ""                 # "ZMC": ids are "ZMC_WIDTH_EXCEEDED", ...
    problem_ids: Any = None                  # namespace of ids; derived from the definitions when None
    tag_manager_class: Any = None            # default: plugins.common.tag_manager.GenericTagManager
    problem_analyzer_class: Any = None       # default: plugins.common.problem_analyzer.GenericProblemAnalyzer
    text_fixer_class: Any = None             # default: plugins.common.text_fixer.GenericTextFixer
    tag_style: Optional[str] = None          # "curly" for {tag}, "square" for [tag]
    star_section_mode: Optional[bool] = None
    # True: a subline's problems are those of the whole string at that line plus
    # the line's own; False: only the line's own.
    analyze_whole_string_first: bool = False
    short_problem_names: Dict[str, str] = {}     # by id suffix; overrides the common table
    color_marker_definitions: Dict[str, str] = {}
    # Shown when the main window has no "show spaces as dots" setting yet.
    show_spaces_as_dots_default: bool = False

    def __init__(self, main_window_ref=None):
        """Initialize a new instance."""
        self.mw = main_window_ref
        self._alias_lookup_signature = None
        self._alias_lookup_cache = None
        if self.problem_definitions:
            self._wire_standard_components()

    def _wire_standard_components(self) -> None:
        """Build the tag manager, problem analyzer and text fixer the class attributes describe."""
        from plugins.common.config_factory import problem_ids
        from plugins.common.problem_analyzer import GenericProblemAnalyzer
        from plugins.common.tag_manager import GenericTagManager
        from plugins.common.text_fixer import GenericTextFixer

        self.problem_definitions_cache = self.problem_definitions
        if self.problem_ids is None:
            self.problem_ids = problem_ids(self.problem_definitions, self.problem_prefix)
        self.tag_manager = (self.tag_manager_class or GenericTagManager)(self.mw)
        traits = {}
        if self.tag_style is not None:
            traits["tag_style"] = self.tag_style
        if self.star_section_mode is not None:
            traits["star_section_mode"] = self.star_section_mode
        self.problem_analyzer = (self.problem_analyzer_class or GenericProblemAnalyzer)(
            self.mw, self.tag_manager, self.problem_definitions, self.problem_ids, **traits
        )
        self.text_fixer = (self.text_fixer_class or GenericTextFixer)(self.mw, self.tag_manager, self.problem_analyzer)
        self.problem_analyzer.game_rules = self
        self.text_fixer.game_rules = self

    def _get_alias_lookup_tables(self, mappings: Dict[str, str]):
        """Build alias lookup tables once for the current mapping contents."""
        # Called for every string: comparing with a copy is exact and twice as fast as hashing the items.
        if self._alias_lookup_cache is not None and mappings == self._alias_lookup_signature:
            return self._alias_lookup_cache
        signature = dict(mappings)

        tag_pattern = re.compile(r'(?:\{[^{}]*\}|\[[^\[\]]*\])')
        reverse: Dict[str, str] = {}
        tag_aliases: Dict[str, str] = {}
        non_tag_to_alias = []
        non_alias_to_tag = []
        for alias, original_tag in mappings.items():
            if not original_tag:
                continue
            if tag_pattern.fullmatch(original_tag):
                reverse.setdefault(original_tag, alias)
            else:
                non_tag_to_alias.append((alias, original_tag))
            if alias:
                if tag_pattern.fullmatch(alias):
                    tag_aliases[alias] = original_tag
                else:
                    non_alias_to_tag.append((alias, original_tag))

        non_tag_to_alias.sort(key=lambda item: len(item[1]), reverse=True)
        non_alias_to_tag.sort(key=lambda item: len(item[0]), reverse=True)
        self._alias_lookup_signature = signature
        self._alias_lookup_cache = (
            reverse,
            tag_aliases,
            non_tag_to_alias,
            non_alias_to_tag,
        )
        return self._alias_lookup_cache

    def load_data_from_json_obj(self, json_data: Any) -> Tuple[list, dict]:
        """Load data from json obj."""
        if isinstance(json_data, list):
            # If it's an empty list, return it as a single empty block
            if not json_data:
                return [[]], {}
            # If it's already a list of lists, return as is
            if all(isinstance(sub, list) for sub in json_data):
                return json_data, {}
            # Otherwise, assume it's a single block containing these items
            return [json_data], {}
        
        if isinstance(json_data, dict):
            # Try to handle common dict-based formats (e.g. { "strings": [...] })
            if "strings" in json_data and isinstance(json_data["strings"], list):
                return self.load_data_from_json_obj(json_data["strings"])
            # Fallback for generic dict: wrap in list? No, probably return as is if it's a block
            # But the UI expects List[List[str]].
            return [], {}

        if isinstance(json_data, str):
            # Kruptar format check: if it contains {END}, split by it
            if '{END}' in json_data:
                raw_strings = re.split(r'\{END\}', json_data)
                processed_strings = []
                for s in raw_strings:
                    cleaned = s.strip('\r\n')
                    # If it's not empty, or it's the last one and contains content
                    if cleaned:
                        processed_strings.append(cleaned)
                    elif s == raw_strings[-1] and s.strip():
                         processed_strings.append(s.strip())
                return [processed_strings], {}
            
            # Fallback: treat as a single block with lines
            lines = json_data.splitlines()
            return [lines], {}
        return [], {}

    def save_data_to_json_obj(self, data: list, block_names: dict) -> Any:
        # If we are dealing with a single block (typical for .txt files)
        """Save data to json obj."""
        if len(data) == 1 and isinstance(data[0], list):
            # If we suspect Kruptar format (or just want to be safe if we loaded it that way)
            # For now, let's assume if we have {END} in the original or if it's multi-line strings
            # we might want to use {END}. But to be safe and consistent with user request:
            # "один блок - одна строка. {END} + порожня строка - симантичний символ"
            return "\n\n".join([str(line) + "\n{END}" for line in data[0]])
        return data
    
    # -- files and the state that goes with them -------------------------------

    def get_file_formats(self) -> List[Any]:
        """The files this game's text lives in: a list of ``core.formats.FileFormat``.

        Each says which extensions it covers and in what shape their content
        reaches ``load_data_from_json_obj`` and leaves ``save_data_to_json_obj``:
        ``"json"`` (parsed), ``"text"`` (a string) or ``"bytes"``. A game with
        its own binary table returns
        ``[FileFormat((".tbl",), "bytes", "Text tables")]`` and parses the bytes
        itself. Default: ``.json`` as JSON and ``.txt`` as text.
        """
        from core.formats import DEFAULT_FORMATS
        return list(DEFAULT_FORMATS)

    def includes_source_file(self, rel_path: str) -> bool:
        """Whether a source file becomes a block of the project. ``rel_path`` is relative to the source folder and
        uses ``/``. A game whose unpacked tree holds one text in many languages keeps only the language it
        translates; the other files stay on disk for the build and the reference columns. Default: True.
        """
        return True

    def parse_table(self, raw: bytes):
        """Parse one game text table (the bytes of a source or translation file) into an object with ``texts()``
        and ``build(texts)``, which returns the file bytes. None: the file is not a table of this game. Default: None.
        """
        return None

    def family_plan(self, sources: List[str], project_dir: Optional[str] = None) -> Any:
        """Declare a family from the source paths the user gave, or None when the game has no family.

        The plugin recognises each source by its content and names its members (see
        ``core/family_projects/model.py``: FamilyMember, FamilyPlan). Core then links the units of the members
        and keeps one translation per shared unit. ``project_dir`` is the project folder, for its character map.
        Default: None (one console, no family).
        """
        return None

    def export_runtime_state(self) -> Any:
        """What the plugin learned while loading and needs again to save.

        Some formats cannot be rebuilt from the strings alone (the keys of a
        table, say). The plugin keeps that in itself while files are loaded;
        the host takes a copy with this hook before anything that re-parses a
        file -- reloading the changes file, a revert, restoring a session --
        and gives it back through ``restore_runtime_state``. It is also stored
        in the session file, so it must be plain JSON data.
        Default: nothing to keep (None).
        """
        return None

    def restore_runtime_state(self, state: Any) -> None:
        """Take back what ``export_runtime_state`` returned. ``None`` means there was nothing."""

    def reset_runtime_state(self) -> None:
        """Forget the loading state: a new file or project is about to be loaded."""

    def session_data_layout(self) -> Optional[int]:
        """The version of the message rows this game's session holds, or None (default) for no versioning.

        A game that changes what a row holds bumps the number. The session manager stamps the version on every
        session it saves. A session stamped with another version, or with none, goes through
        ``migrate_session_snapshot`` before it is restored.
        """
        return None

    def migrate_session_snapshot(self, snapshot: dict) -> dict:
        """Map a session saved with another layout to the current rows.

        Return the snapshot with ``data_layout`` set to ``session_data_layout()`` when the rows can be used. Return
        it without that key to refuse it: the project then opens from its files. Default: unchanged, which refuses
        a session that has no matching layout.
        """
        return snapshot

    def set_load_role(self, role: str) -> None:
        """``"translation"`` while the host parses a translation file with ``load_data_from_json_obj`` (the project
        load, the changes file, the re-parse after a save or a revert, the Project Manager's counts), ``"source"``
        after. For a format whose source file can also hold the translation (several languages in one file), so a
        parse returns the right language.
        Default: nothing to do."""

    def after_project_saved(self, project_dir: str) -> None:
        """Called on the save worker after a project save wrote its files, with the project folder.

        For a game whose projects share texts (a family): bring the other projects up to date with the edit.
        An error is logged and does not fail the save. Default: nothing to do.
        """

    def prepare_save_context(self, context: Any) -> None:
        """Called before ``save_data_to_json_obj`` for each file of a project.

        ``context`` is a ``core.formats.SaveContext``: which data blocks go into
        the file (``block_indices``), the state exported before the save began
        (``runtime_state``), the file's path inside the project and
        ``existing_versions()`` -- the bytes of the file as it exists now
        (translation copy first, then the source), for formats that are
        written by patching the existing file. Default: nothing to prepare.
        """

    def get_enter_char(self) -> str:
        """Get the enter char."""
        return '\n'
        
    def get_shift_enter_char(self) -> str:
        """Get the shift enter char."""
        return '\n'

    def get_ctrl_enter_char(self) -> str:
        """Get the ctrl enter char."""
        return '\n'

    def convert_editor_text_to_data(self, text: str) -> str:
        """Convert editor text to data."""
        return self.replace_aliases_with_tags(text)

    def get_display_name(self) -> str:
        """Get the display name."""
        if self.mw and hasattr(self.mw, 'display_name'):
            return self.mw.display_name
        return "Base Game (No Plugin)"

    def should_auto_match_story_context(self, block_idx: int, string_idx: int) -> bool:
        """Whether this physical string may participate in automatic dialogue matching."""
        return True

    def get_translation_context_for_string(self, block_idx: int, string_idx: int) -> Dict[str, Any]:
        """Game metadata that should accompany this string in AI workflows.

        The engine recognises these keys and assigns their VALUES no meaning --
        it never compares them against anything game-specific. Every value, and
        what it implies, belongs to the plugin:

        ``window_type`` (str)
            Inserted as ``Window Type: <value>``.
        ``content_role`` (str)
            Inserted as ``Content Role: <value>``. Free-form.
        ``role_instruction`` (str)
            Inserted verbatim as the instruction for that role. This is how a
            plugin teaches the model what its own roles mean without the engine
            having to know.
        ``has_speaker`` (bool)
            ``False`` marks the line as not spoken dialogue, so no speaker is
            looked up for it. Omit it when the line is ordinary dialogue.
        ``glossary_section`` (str)
            Section a new term from this line goes into.
        ``force_glossary`` (bool)
            Marks the line as one that must produce a glossary entry.
        ``layout_class`` (str)
            ``"prose"``: Picoripi breaks the lines of each page itself with the
            game's font (dialogue, descriptions). ``"lines"``: one source line is
            one output line (menus, names, choices, credits). Omitted: the engine
            guesses from the source text.

        Default: no metadata.
        """
        return {}

    def get_capabilities(self) -> Set[str]:
        """Optional abilities this plugin declares, for the build wizard.

        Lets the engine offer only the steps a plugin can actually perform,
        instead of presenting every stage and failing halfway. Declaring nothing
        is a complete answer: the pipeline wizard still offers the whole path
        that works on extracted text alone.

        Recognised names, documented in docs/wiki/3_Plugin_Developer_Guide.md:
        ``glossary_seed`` (``get_glossary_seed_entries``),
        ``external_lore`` (``get_external_lore``),
        ``speaker_attribution`` (``get_speaker_for_string``),
        ``message_window_preview`` (per-kind message windows, pagination, dump
        frames in the BFN preview when you have game files or a decompilation),
        ``strict_tags`` (an AI reply that loses, adds or changes a ``{tag}`` of
        its source is refused and asked again: for games whose control codes all
        matter). Default: none.
        """
        return set()

    def is_placeholder_speaker(self, name: str) -> bool:
        """Whether this speaker identity is an internal id, not a name to show.

        ``get_speaker_for_string`` returns whatever the game data calls a
        character, and games spell that in their own terms: an actor placement
        name, a voice-bank index, a table row. Those group a character's lines
        correctly but mean nothing to a translator, so the script-merge step
        offers to replace them with the name a marked-up script uses.

        Say ``False`` for identities that are already display names -- a
        curated character name, or a marker like "System" that no character
        should ever be voted onto. Default: every identity is a candidate,
        which is the safe answer for a plugin that returns raw ids.
        """
        return True

    def get_glossary_seed_entries(self) -> List[Dict[str, Any]]:
        """Glossary material read straight out of the game's own data.

        Some games name their own terms: an item window already pairs a name
        with an icon and an explanation, a location plate already holds a place
        name. Where that is true, the terms need no AI pass to be discovered --
        the plugin hands them over and the build seeds them directly.

        Returns a list of dicts with:
        ``term`` (required), ``description``, ``section``, ``icon``,
        ``source_ref`` (free-form provenance, e.g. block/string coordinates).
        Default: nothing to seed.
        """
        return []

    def get_speaker_for_string(self, block_idx: int, string_idx: int) -> Optional[str]:
        """Who speaks this line, when the game's own data records it.

        Some games bind a conversation to the character who holds it, in data
        rather than in code. Where that is true this is authoritative and needs
        no marked-up script, so the engine uses it to fill rows the user has not
        covered -- never to overwrite a choice the user made.

        Return the name as the game spells it; the glossary turns that into the
        display name. None when it cannot be told. Default: no answer.
        """
        return None

    def get_addressee_for_string(self, block_idx: int, string_idx: int,
                                speaker: Optional[str] = None) -> Optional[str]:
        """Who this line is spoken TO, when the game's data can say.

        Translations into languages with a T-V distinction or gendered address
        need this: the same sentence is worded differently to a child, a stranger
        or a monarch. Knowing the speaker is only half of it.

        ``speaker`` is the already-resolved speaker of this line, passed in so a
        plugin need not redo that work (resolving it is the engine's job and is
        expensive). Return a display name, or None when it cannot be told --
        a wrong addressee is worse than none.
        """
        return None

    def get_duplicate_context_for_string(self, block_idx: int, string_idx: int) -> Optional[Dict[str, Any]]:
        """The context that decides whether two strings with the same text may share one translation (D46).

        Default None: the engine compares the window (``lines_per_window``) and the translation context
        (``get_translation_context_for_string``), so a text repeated in another window or with other layout
        text is translated again. A plugin whose windows vary but whose translation does not returns a dict
        here: the dict replaces those two values in the duplicate key, and the key keeps the speaker, the
        addressee and the user's story-context override. Put only what the translation depends on in it. The
        dict must be JSON-serialisable and equal for every place that may share a translation. The fit to
        each place is then checked by ``get_text_fit_problems_for_string``.
        """
        return None

    def get_external_lore(self, term: str) -> Optional[str]:
        """Background knowledge about a term from a source outside the game.

        For games with a community reference (a wiki, a published guide) a
        plugin may look the term up and return prose the describe pass can use.
        Whether such a source exists, and whether it is trustworthy, is entirely
        the plugin's business. Default: no external source.
        """
        return None

    def get_external_reference_url(self, term: str) -> Optional[str]:
        """Return an external web reference or wiki URL for ``term``, or None.

        For games with a community reference (a wiki, a database, a guide),
        a plugin may provide a web URL for the term so users can inspect external
        lore in a browser with one click. Default: no external URL.
        """
        return None

    def supports_reference_patch(self) -> bool:
        """Whether this plugin supports loading an external reference translation patch."""
        return False

    def get_reference_language_label(self) -> str:
        """Return the UI display label for the reference translation tab.

        Examples: 'Russian (RU)', 'German (DE)', 'Japanese (JA)'. Default: 'Reference'.
        """
        return "Reference"

    def load_reference_patch(
        self, patch_path: str, block_names: Optional[List[str]] = None
    ) -> Dict[Tuple[int, int], str]:
        """Load and parse an external reference translation patch for the active project.

        Args:
            patch_path: Path to the directory or file containing the reference translation patch.
            block_names: Optional list of project block names to map against.

        Returns:
            A mapping of (block_idx, string_idx) -> reference_text.
        """
        return {}

    def load_multi_reference(
        self, patch_path: str, block_names: Optional[List[str]] = None
    ) -> Dict[str, Dict[Tuple[int, int], str]]:
        """Load and parse reference translation files for multiple languages (e.g. from an unpacked ROM).

        Args:
            patch_path: Path to the directory containing reference patches or an unpacked ROM.
            block_names: Optional list of project block names to map against.

        Returns:
            A mapping of language_label -> {(block_idx, string_idx): reference_text}.
            Default implementation delegates to load_reference_patch() under get_reference_language_label().
        """
        ref_dict = self.load_reference_patch(patch_path, block_names=block_names)
        if ref_dict:
            label = self.get_reference_language_label()
            return {label: ref_dict}
        return {}

    def default_reference_path(self) -> Optional[str]:
        """Optional reference source when no path was configured; return metadata only, without disk access.

        The host calls this after project metadata is available. Parsing and discovery use the normal reference
        worker. Returning None preserves explicit-reference-only behaviour.
        """
        return None

    def unpack_reference(self, path: str, project_dir: str, progress, is_cancelled) -> Optional[str]:
        """Unpack a reference file the user picked (a game image) into a folder of the project; return that folder.

        Runs on a worker thread (no widgets): ``progress(percent, text)`` and ``is_cancelled()`` are passed in.
        Return None when the path is read as it is (a folder, or a file ``load_multi_reference`` reads itself);
        None after a cancel too. The host then stores the returned folder as the reference path.
        """
        return None

    def get_problem_definitions(self) -> Dict[str, Dict[str, Any]]:
        """Get the problem definitions."""
        return self.problem_definitions

    def get_color_marker_definitions(self) -> Dict[str, str]:
        """Returns descriptions for manual color markers."""
        return self.color_marker_definitions

    def get_spellcheck_ignore_pattern(self) -> str:
        """Returns a regex pattern of sequences to ignore during spellcheck (e.g. tags, control codes)."""
        # Default: ignore standard curly and square bracket tags
        patterns = [r'\{[^}]*\}', r'\[[^\]]*\]']
        
        # Add control codes from plugin if defined
        # We check both class attribute and module-level constant
        codes = []
        if hasattr(self, 'CONTROL_CODES'):
            codes = self.CONTROL_CODES
        else:
            # Try to get from the module where the subclass is defined
            import sys
            module = sys.modules.get(self.__class__.__module__)
            if module and hasattr(module, 'CONTROL_CODES'):
                codes = module.CONTROL_CODES
        
        if codes:
            # Escape each code to handle special regex characters like backslash or dots
            escaped_codes = [re.escape(c) for c in codes]
            patterns.extend(escaped_codes)
            
        return '|'.join(patterns)

    def analyze_subline(self,
                        text: str,
                        next_text: Optional[str],
                        subline_number_in_data_string: int,
                        qtextblock_number_in_editor: int,
                        is_last_subline_in_data_string: bool,
                        editor_font_map: dict,
                        editor_line_width_threshold: int,
                        full_data_string_text_for_logical_check: str,
                        is_target_for_debug: bool = False,
                        logical_hard_limit: Optional[int] = None) -> Set[str]:
        """Analyze subline."""
        analyzer = getattr(self, "problem_analyzer", None)
        if analyzer is None:
            return set()
        own = analyzer.analyze_subline(
            text, next_text, subline_number_in_data_string, qtextblock_number_in_editor,
            is_last_subline_in_data_string, editor_font_map, editor_line_width_threshold,
            full_data_string_text_for_logical_check, is_target_for_debug,
            logical_hard_limit=logical_hard_limit,
        )
        if not self.analyze_whole_string_first:
            return own
        whole = analyzer.analyze_data_string(
            full_data_string_text_for_logical_check, editor_font_map, editor_line_width_threshold, logical_hard_limit
        )
        if subline_number_in_data_string < len(whole):
            whole[subline_number_in_data_string].update(own)
            return whole[subline_number_in_data_string]
        return own

    def autofix_data_string(self,
                             data_string: str,
                             editor_font_map: dict,
                             editor_line_width_threshold: int,
                             logical_hard_limit: Optional[int] = None,
                             allowed_problems: Optional[Set[str]] = None,
                             block_idx: Optional[int] = None,
                             string_idx: Optional[int] = None,
                             page_local: bool = False,
                             disable_pagination: bool = False) -> Tuple[str, bool]:
        """Autofix data string."""
        fixer = getattr(self, "text_fixer", None)
        if fixer is None:
            return data_string, False
        return fixer.autofix_data_string(
            data_string, editor_font_map, editor_line_width_threshold, logical_hard_limit, allowed_problems,
            block_idx, string_idx, page_local, disable_pagination,
        )

    def process_pasted_segment(self,
                                segment_to_insert: str,
                                original_text_for_tags: str,
                                editor_player_tag_const: str) -> Tuple[str, str, str]:
        """Process pasted segment."""
        return segment_to_insert, "OK", ""
        
    def get_base_game_rules_class(self):
        """Get the base game rules class."""
        return BaseGameRules

    def get_default_tag_mappings(self) -> Dict[str, str]:
        """Get the default tag mappings."""
        return {}

    def get_force_alias_wrapping(self) -> Dict[str, Tuple[str, str]]:
        """``{force alias: (opening tag, closing tag)}`` for a name the game itself draws in a colour.

        A force alias (``{F:Link}``) reaches the model as a plain word it can inflect; when the game renders that
        name coloured (Minish Cap draws the player's name green), the word is sent wrapped in these tags so the
        translation keeps the colour around the declined form. Empty: the word is sent bare.
        """
        return {}

    def get_dynamic_name_tags(self) -> Dict[str, str]:
        """Return a mapping of {tag_string: replacement_name} for dynamic in-game names.

        These tags are substituted *before* stripping tags during script-matching distillation,
        so that a name tag in the game text matches the written-out name used in
        an external script (e.g. a horse's name tag matching 'Epona').
        The dict key must be the exact tag string as it appears in editor text.
        """
        return {}
    
    def get_tag_checker_handler(self) -> Optional[Any]:
        """Get the tag checker handler."""
        return None
        
    def get_short_problem_name(self, problem_id: str) -> str:
        """Get the short problem name."""
        from plugins.common.config_factory import SHORT_PROBLEM_NAMES, problem_suffix

        suffix = problem_suffix(problem_id, self.problem_prefix)
        if self.problem_prefix and suffix != problem_id:
            short = self.short_problem_names.get(suffix) or SHORT_PROBLEM_NAMES.get(suffix)
            if short:
                return short
        problem_definitions = self.get_problem_definitions()
        return problem_definitions.get(problem_id, {}).get("name", problem_id)

    def get_plugin_actions(self) -> List[Dict[str, Any]]:
        """Get the plugin actions."""
        return []

    def get_voice_clips(self, project_dir: str) -> List[Dict[str, Any]]:
        """Voice clips the plugin exports, replaces and plays: dicts with ``id``, ``title`` and ``disc`` (the
        .bin the original clip is read from). Empty: the game has no voice clips."""
        return []

    def export_voice_clip(self, clip_id: str, disc_path: str, wav_path: str) -> float:
        """Write the original clip to a WAV; returns its length in seconds."""
        raise NotImplementedError

    def import_voice_clip(self, clip_id: str, disc_path: str, wav_path: str, voice_dir: str) -> float:
        """Check a translated WAV against the clip's sectors on the disc and keep it in ``voice_dir``."""
        raise NotImplementedError

    def apply_voice_clips(self, build_disc_path: str, voice_dir: str) -> int:
        """Write every translated clip of ``voice_dir`` into a build .bin; returns how many were written."""
        return 0

    def get_text_representation_for_editor(self, data_string_subline: str) -> str:
        """Get the text representation for editor."""
        return self.replace_tags_with_aliases(data_string_subline)

    def replace_tags_with_aliases(self, text: str) -> str:
        """Replace complete tag tokens with aliases.

        Alias values are tags, not arbitrary substrings.  Exact token matching
        prevents a mapping for ``{escape:0:0037}`` from corrupting the longer
        ``{escape:0:003700}`` tag.
        """
        if not self.mw or not hasattr(self.mw, 'default_tag_mappings') or not self.mw.default_tag_mappings:
            return text
        mappings = self.mw.default_tag_mappings
        reverse, _, non_tag_mappings, _ = self._get_alias_lookup_tables(mappings)
        result = re.sub(
            r'\{[^{}]*\}|\[[^\[\]]*\]',
            lambda match: reverse.get(match.group(0), match.group(0)),
            str(text),
        )
        for alias, original_tag in non_tag_mappings:
            result = result.replace(original_tag, alias)
        return result

    def replace_aliases_with_tags(self, text: str) -> str:
        """Replace complete alias tokens with their stored tags."""
        if not self.mw or not hasattr(self.mw, 'default_tag_mappings') or not self.mw.default_tag_mappings:
            return text
        mappings = self.mw.default_tag_mappings
        _, tag_aliases, _, non_tag_mappings = self._get_alias_lookup_tables(mappings)
        result = re.sub(
            r'\{[^{}]*\}|\[[^\[\]]*\]',
            lambda match: tag_aliases.get(match.group(0), match.group(0)),
            str(text),
        )
        for alias, original_tag in non_tag_mappings:
            result = result.replace(alias, original_tag)
        return result

    def get_text_representation_for_preview(self, data_string: str) -> str:
        """Get the text representation for preview."""
        newline_symbol = "↵"
        if self.mw and hasattr(self.mw, "newline_display_symbol"):
            val = self.mw.newline_display_symbol
            if isinstance(val, str):
                newline_symbol = val
        aliased = self.replace_tags_with_aliases(str(data_string))
        processed = aliased.replace('\n', newline_symbol)
        show_dots = self.show_spaces_as_dots_default
        if self.mw and isinstance(getattr(self.mw, "show_multiple_spaces_as_dots", None), bool):
            show_dots = self.mw.show_multiple_spaces_as_dots
        if show_dots:
            from utils.utils import convert_spaces_to_dots_for_display
            processed = convert_spaces_to_dots_for_display(processed, True)
        return processed

    def prepare_preview_glyph_text(self, text: str) -> Tuple[str, Optional[List[Optional[str]]]]:
        """Prepare raw string text for the visual (BFN) preview renderer.

        Returns (clean_text, per_char_colors). clean_text has all control tags
        removed; per_char_colors is either None (single default color) or a list
        aligned with clean_text where each entry is a "#rrggbb" string or None.
        Plugins override this to substitute dynamic names and map in-game color
        tags to real text colors.
        """
        import re
        cleaned = str(text)
        pattern = self.get_spellcheck_ignore_pattern()
        if pattern:
            try:
                cleaned = re.sub(pattern, "", cleaned)
            except Exception as exc:
                log_debug(f"base_game_rules.BaseGameRules.prepare_preview_glyph_text: ignored {exc!r}")
        cleaned = re.sub(r'\{[^}]*\}', "", cleaned)
        cleaned = re.sub(r'\[[^\]]*\]', "", cleaned)
        return cleaned, None

    def get_custom_preview_widget(self, main_window: Any) -> Optional[Any]:
        """A widget that draws the current text in the game's own viewer, in place of the BFN preview.

        The host docks it above the BFN preview column and hides that preview. The host calls ``refresh()``
        after each selection change and text edit, and ``update_preview_text(text, original=...)`` as it does
        for the BFN preview. The widget reads the project through ``main_window``. It must have ``shutdown()``,
        which the host calls before it deletes the widget. Default: None (the BFN preview is used).
        """
        return None

    def get_string_layout(self, block_idx: int, string_idx: int) -> Optional[Dict[str, Any]]:
        """Per-string layout defaults derived from game data (e.g. the message's
        window type): {"warn_width": int, "max_width": int, "font_file": str,
        "lines_per_page": int}. Any key may be omitted.

        Resolution priority in the app: explicit per-string metadata override >
        this hook > global plugin settings. Default: no game-derived layout.
        """
        return None

    def fit_text_to_window(self, text: str, block_idx: Optional[int], string_idx: Optional[int]) -> Optional[str]:
        """A translation re-wrapped to its window with the game's own line and page break codes.

        Used when an AI translation is applied and its lines do not fit (``TextFormatter``), so a game whose
        windows break pages with a control code, measure names or keep answer lines apart wraps its own way.
        Default: None (the generic wrapping by ``get_string_layout`` widths).
        """
        return None

    def get_reflow_rules(self, block_idx: int, string_idx: int) -> Optional[Dict[str, Any]]:
        """How the re-wrap of finished translations (``core/reflow.py``) may treat one string.

        None: the window shows the lines as typed (a sign, a letter, a menu); keep them. Else a dict, every key
        optional: ``skip_page(page) -> reason`` or None; ``grow`` (a page may use all its lines per page, not
        only as many as it or the original had); ``hard_break`` (regex of tags next to which a break stays);
        ``glue_left`` (regex of tags that take no space before them); ``keep_first_line`` (bool);
        ``measure_as(line) -> line`` (names the game inserts, at their widest); ``page_break`` (regex of the tag
        that ends a text box: boxes are the pages, instead of a fixed number of lines or blank lines);
        ``line_prefix`` (regex of a tag that opens every line of a box, such as centring: put on every new line);
        ``warn_width`` (the widest line to lay out, when the original stays well inside what the window accepts).

        Default: only pages without any tag or control code are re-broken, because the plugin has not said what
        its tags do.
        """
        marked = re.compile(r"[\[\]{}<>\\%$@#|^_▶▷■□]")
        return {"skip_page": lambda page: "tags the plugin does not describe" if marked.search(page) else None}

    def get_reflow_companions(self, project_dir: str) -> List[str]:
        """Other project files that show the same words: a re-wrap of this project must fit their windows too.

        For a game with two editions sharing their text (``after_project_saved``). Default: none.
        """
        return []

    def get_text_fit_problems_for_string(self, block_idx: int, string_idx: int, text: str) -> List[str]:
        """The layout problems that stop ``text`` from fitting the place ``(block_idx, string_idx)`` (D46).

        Checked before a translation is written to a place it was not made for: a repeated translation,
        a memory row or a series row (``text_fits_place``). ``text`` is in editor form (the text the editor
        shows, after ``get_text_representation_for_editor``). Return the problem ids (short, stable strings
        the plugin defines), or an empty list when the text fits. Only layout belongs here: a check that
        needs a render of the page or the editor's current text is left to the issue scan. Default: no
        problems, so the line-count contract alone decides.
        """
        return []

    # -- message windows (capability "message_window_preview") ------------------
    # A game that shows text in several kinds of window can teach the preview to
    # draw them. All of it is optional and does nothing until the plugin lists
    # "message_window_preview" in get_capabilities().

    def get_window_presets(self) -> List[Any]:
        """Window kinds the preview can be forced to show, for the user to cycle through.

        ``None`` stands for "follow the message" and comes first. The other
        values are the plugin's own keys; the host only hands them back.
        Default: only ``None``.
        """
        return [None]

    def get_window_preset_label(self, preset: Any, auto_style: Optional[Dict[str, Any]] = None) -> str:
        """Short name of a preset for the bar under the preview.

        ``auto_style`` is the style of the current message, given when
        ``preset`` is None so the label can say what "Auto" resolved to.
        """
        return "Auto" if preset is None else str(preset)

    def get_window_preset_labels(self) -> List[str]:
        """Every label the bar may show; it is sized to the longest so it does not jump."""
        return [self.get_window_preset_label(preset) for preset in self.get_window_presets()]

    def get_window_style_for_preset(self, preset: Any) -> Optional[Dict[str, Any]]:
        """The window style to paint when the user forces ``preset`` (same shape as
        ``get_preview_window_style`` returns). None: the preset is not known."""
        return None

    def get_window_frame(self, style: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """The game's own window for a style, read from its files.

        Returns ``{"geometry": {...}, "image": QImage}`` or None when the files
        are not available; the preview then draws the plain frame of ``style``.
        """
        return None

    def get_window_item_icon(self, block_idx: Optional[int], string_idx: Optional[int]) -> Optional[Any]:
        """The picture (QImage) shown in the icon slot of an item window for this message, or None."""
        return None

    def get_window_text_offset_y(self, text_box_height: float, font_height: float, line_space: float,
                                 max_lines: int, used_lines: int) -> float:
        """How far down the game moves the first line inside the text box (its own
        vertical centring), in game pixels. Default: no shift."""
        return 0.0

    def get_window_layout_groups(self) -> List[Tuple[str, str, Optional[Tuple[str, ...]]]]:
        """Rows of the "limits by window type" table in Settings: ``(key, label, kinds)``.

        ``kinds`` are the keys of the layouts document the row writes to; None
        means its ``default`` entry. Default: no table.
        """
        return []

    def get_window_layouts_document(self) -> Optional[Dict[str, Any]]:
        """The stored per-window limits: ``{"default": {...}, "kinds": {key: {...}}}``, each entry
        with ``warn_width``, ``max_width``, ``lines_per_page``. None: nothing to edit."""
        return None

    def save_window_layouts_document(self, document: Dict[str, Any]) -> None:
        """Store the document edited in Settings. Raise to report a failure."""

    def get_ai_flow_context_for_string(self, block_idx: int, string_idx: int) -> Optional[str]:
        """Per-line game-script flow context for the AI translation prompt.

        Plugins that can reconstruct the game's dialogue graphs from its data
        return a short English annotation: which conversation the line belongs
        to, its position, branch conditions and follow-up game actions.
        Default: no flow data.
        """
        return None

    def get_ai_flow_group_for_string(self, block_idx: int, string_idx: int) -> Optional[str]:
        """An id of the conversation the line belongs to, or None.

        Lines with the same id are sent to the model in the same request
        whenever they fit, so that a question stays with its answers and a
        choice with its options. The id only has to be equal for lines of one
        conversation and different for lines of another -- across all blocks.
        Default: no grouping.
        """
        return None

    def get_ai_flow_overview(self, block_idx: int, string_indices) -> Optional[str]:
        """Conversation outlines covering the given string indices, used as a
        chunk-level context section in AI translation prompts. Default: None."""
        return None

    def get_scene_context_for_string(self, block_idx: int, string_idx: int) -> Dict[str, Any]:
        """Game-truth scene evidence for one line, for the Story Timeline window.

        Plugins that can mine the game's own data return a dict with any of:
        ``resource`` (the file this line came from), ``msg_group`` (its resource
        group), ``flow_ids``, ``candidate_actors`` (characters that own this
        text, may be ambiguous), ``flow_summary`` (per-line conversation
        context), ``location_candidates`` (places that use this resource).
        Default: no data.
        """
        return {}

    def get_virtual_folders(self, block_idx: int, text_of: Callable[[int], str]) -> List[Dict[str, Any]]:
        """Plugin folders under one physical block in the block tree.

        Returns nodes shown in order under the block. Each node is
        ``{"title": str, "rows": [(block_idx, string_idx), ...], "children": [...]}``.
        A node with ``children`` gets its rows from them (their union, in order);
        a node without children lists its own ``rows``. A row may sit in several
        folders. Selecting a folder shows its rows in the strings list, in the
        order given. ``text_of(string_idx)`` returns the current text of a string
        of this block (its original text when the translation is blank), so a
        title the translator edits shows after the tree next rebuilds. Build the
        nodes from data already in memory: this runs on the UI thread.
        Default: no folders.
        """
        return []

    def get_syntax_highlighting_rules(self) -> List[Tuple[str, QTextCharFormat]]:
        """Get the syntax highlighting rules."""
        tag_manager = getattr(self, "tag_manager", None)
        return tag_manager.get_syntax_highlighting_rules() if tag_manager is not None else []

    def get_legitimate_tags(self) -> Set[str]:
        """Get the legitimate tags."""
        tag_manager = getattr(self, "tag_manager", None)
        return tag_manager.get_legitimate_tags() if tag_manager is not None else set()

    def get_series_tag_map(self) -> Optional[Any]:
        """How this game writes its control tags, for the reuse of a translation across the games of a series.

        Returns a ``plugins.common.series_tags.TagMap``: the syntax name, a regex that finds one tag, and a kind
        for each tag. Two games carry a translation across only when their kinds match in order; the tags of the
        carried text are then written in this game's syntax. A tag whose ``kind_of`` returns None keeps its text out
        of every cross-game match. Default: None, meaning the game declares no tag kinds and its series rows match
        on exact text only.
        """
        return None

    def reference_worker_rules(self) -> Optional[Tuple[Any, Any]]:
        """Rules for a reference parse on a worker thread: ``(rules, window)``, built on the window's thread.

        ``rules`` answers ``load_multi_reference`` on the worker and must not read the window. ``window`` is the window
        copy whose tag aliases the host copies back on the window's thread (``ReferenceManager.adopt_aliases``), or
        None. Default: None, meaning the parse runs on the window's thread as before.
        """
        return None

    def get_tag_tooltip(self, tag: str) -> str:
        """Return an optional human-readable explanation for an editor tag."""
        return ""

    def get_problem_detail(self, block_idx: int, string_idx: int, problem_id: str) -> str:
        """Return an optional detail for one problem of one string, shown under its name in the editor tooltip."""
        return ""

    def get_context_menu_actions(self, editor_widget, selected_text: Optional[str]) -> List[Dict[str, Any]]:
        """Get the context menu actions."""
        return []

    def calculate_string_width_override(self, text: str, font_map: dict, default_char_width: int = 6) -> Optional[int]:
        """Calculate string width override."""
        return None

    def line_widths(self, text: str, font_map: dict) -> Optional[List[int]]:
        """The width of each deliberate line (split by newline) of a whole message, in the game's window context.

        A game whose window changes a line's room (a portrait, a name box) returns one number per line, measured
        with the context of the whole message (``check_fit`` passes every line of a string through it). Default:
        None, and each line is measured alone with ``calculate_string_width_override``.
        """
        return None

    def get_editor_page_size(self) -> int:
        """Get the editor page size."""
        return 2

    def get_custom_context_tags(self) -> Dict[str, List[Dict[str, str]]]:
        """Get the custom context tags."""
        if self.mw and hasattr(self.mw, 'context_menu_tags'):
            return self.mw.context_menu_tags
        return {"single_tags": [], "wrap_tags": []}

    def save_custom_context_tags(self, tags_data: dict) -> None:
        """Save custom context tags."""
        if self.mw and hasattr(self.mw, 'context_menu_tags'):
            self.mw.context_menu_tags = tags_data
            if hasattr(self.mw, 'settings_manager'):
                self.mw.settings_manager.save_settings()

    def get_font_for_block(self, block_idx: int) -> Optional[Dict[str, str]]:
        """Returns a dict with 'original_font_name' and 'font_name' if block has specific font overrides."""
        return None

    def get_font_sources(self) -> List[Dict[str, Any]]:
        """The game's bitmap fonts, for the font editor to open from a project and save back.

        Each entry: ``label``; ``format`` (``bfn``, ``n64``, ``g1t``, ``g1n``, ``bffnt`` (Switch), ``bcfnt`` (3DS
        BCFNT / BFFNT), ``bffnt_wiiu`` (Wii U BFFNT), ``brfnt`` (Wii RFNT), ``qbf``, ``gzf``, ``bfotf``, ``ttf`` (a plain TrueType / OpenType file, the ``bfotf`` model), ``tmp_sdf``
        (Unity TextMesh Pro SDF font, atlas PNG as ``companion``), ``bmfont`` (AngelCode BMFont text font, its DDS pages as a
        ``companion`` glob), ``mgs``, ``mgs1``, ``mgs1_hd`` (M2's 4x PlayStation
        font), ``mgs_nht`` (MGS2 / MGS3 Master Collection ``MGS_Font_nht.raw``), ``m2`` (M2 PSB font), ``nftr`` (DS NFTR), ``lz10_nftr`` (DS NFTR inside LZ10, Zelda Spirit Tracks), ``layton_nftr`` (Professor Layton NFTR inside BIOS compression), ``layton_gfnt`` (Professor Layton GFNT fonts), ``layton_hd`` (Professor Layton HD port font atlas), ``gen4_glyphs`` (DS Gen 4 font bins: Diamond / Pearl, Platinum, HeartGold), ``cv_nds`` (DS Castlevania), ``ffta2`` (FFTA2 DS font),
        ``xf`` and ``g4font`` (Level-5), ``jade`` / ``brfna`` / ``swf_font`` / ``rrr_errfont`` (Raving Rabbids: Jade FONTDESC, Wii
        archived fonts, Flash DefineFont3, the Rabbids 2 disc error font), ``fntg`` (EA FntG, Wii), ``laft`` (Monolith Soft LAFT, Switch Xenoblade), ``jfnt`` (One Piece Unlimited World Red `JFNT`), ``nlg_font`` (Luigi's Mansion: Dark Moon), ``phyre_bmf`` (Dragon Quest Builders PhyreEngine bitmap fonts), ``pw_xpr`` (Peace Walker `*_FONT.xpr` XPR2 font packs), ``l5_fnt`` (Fantasy Life `FNT` fonts), ``ubiart_tfn`` (UbiArt `.tfn.ckd` fonts of the 3DS builds), ``asw_jfnt`` (Arc System Works `jFNT` atlas font, Dragon Ball Fusions), ``cfna`` (3DS archived fonts `CFNA`, NintendoWare ArchiveFont), ``cop_fnt`` (Agatsuma FD fonts,
        Code of Princess; the ``bcfnt`` backend also takes ``bottom_up`` for Capcom 3DS fonts), ``fe13_bfnt``
        (Fire Emblem Awakening), ``pmd_font`` (Spike Chunsoft 3DS ``.dic`` + ``.img``), ``vagrant`` (Vagrant Story),
        ``gba_tiles``,
        ``cv_gba`` (1-bit glyph records of the GBA Castlevania games), ``retro_font`` / ``retro_font_gx`` / ``retro_font_gc`` (Retro
        Studios), ``pgf`` (PSP), ``twewy``, ``policenauts``, ``lunar``, ``texture_grid`` (a glyph grid in one texture), ``cells`` (fixed-size glyph cells in a byte range),
        ``zelda3`` (the zelda3 PC port's ``font.png``), ``eternal_darkness`` (glyph grid in a TPL, widths in a
        companion pack), ``fragile_dreams`` (Fragile Dreams FONT: glyph boxes in TPL pages), ``is_obd`` (Infinite Space), ``dq9`` (Dragon Quest IX) ``mof_font`` (Mirror of Fate ``.bfont``: a CGFX atlas with an MST glyph table) or ``mt_font`` (Capcom MT Framework
        GFD / lfd glyph boxes in an MT TEX page, the page as ``companion``)); ``path`` -- a path or glob relative to the project's source folder, or a list of them (the first that
        matches wins; a single-file project's file is used as it is); optional ``member`` (a glob
        of files inside the archive at ``path``); optional ``companion`` (a second file the font needs,
        relative to the source folder, read and saved with it: the texture of a Level-5 ``g4font``; a glob takes
        every matching file, e.g. the pages of a ``bmfont``);
        ``font_map`` (name of the width map the font
        feeds, written to the project's ``font_maps`` folder on save); ``params`` (the format's
        game constants: cell grid, ROM offsets... -- see ``core/font_formats``).
        Default: the list in ``font_sources.json`` next to the plugin's rules, or none.
        """
        return self._plugin_json_list("font_sources.json")

    def get_texture_sources(self) -> List[Dict[str, Any]]:
        """The game's textures with text in them (title cards, menu labels...), for the Textures window.

        Each entry: ``label``; ``kind`` (``title_screen``, ``area_card``, ``menu_label``...); ``format``
        (``bti``, ``tpl``, ``tpl_ctr`` (the New 3DS port of a Wii TPL), ``bflim`` (3DS and Wii U BFLIM, 3DS BCLIM), ``ctpk``, ``cgfx`` (3DS CGFX), ``dmp`` (Dragon Quest VII 3DS), ``ctrt`` (Kingdom Hearts 3D ``.ctt``) / ``l2d`` (its ``.l2d`` layouts with CTRT pictures inside), ``stex`` (Atlus 3DS STEX),
        ``ctxb``, ``bntx``, ``g1t``, ``g4tx``
        and ``imgc`` (Level-5), ``j3d`` (GameCube / Wii BMD / BDL model textures), ``gba`` (GBA tiles in a packed
        multiboot program), ``gtx`` (Wii U GX2), ``bfres`` (Wii U BFRES FTEX), ``mibl`` / ``wilay`` (Monolith Soft MIBL
        textures and ``.wilay`` layouts, Switch Xenoblade), ``ctxr`` (MGS2 / MGS3 Master Collection ``.ctxr``: Switch NVN, PC TXTR 7), ``fr3`` (Jak and Daxter level files of the OpenGOAL port: RGBA8, BC1 and BC3 records), ``xenos`` (Xbox 360 tiled pictures, Hard Corps: Uprising), ``layton_bg``, ``layton_ani``, ``layton_arj``, ``layton_cani``, ``layton_gfsp``, ``layton_limg`` (Professor Layton DS pictures and animation atlases), ``jimg`` (One Piece Unlimited World Red `jIMG`), ``nlg_tex`` (Luigi's Mansion: Dark Moon), ``phyre`` (PhyreEngine `.NXGL.phyre`, Dragon Quest Builders), ``pw_txp`` (Peace Walker `*.txp` DDS packs), ``sh2tex`` (Silent Hill 2 PC `.tex` / `.tbn2`), ``tga`` (Silent Hill 2 Enhanced Edition TGA atlas), ``ztex`` (Fantasy Life `ztex`), ``gmio`` (Digimon World `GMIO`), ``bch`` (3DS BCH, Capcom Ace Attorney Trilogy),
        ``rtex`` (Agatsuma RTEX, Code of Princess 3DS / Switch), ``jade`` / ``jade_jtx`` (Jade engine textures),
        ``shpg`` (EA SHPG, Wii), ``txtr`` /
        ``txtr_gx`` (Retro TXTR), ``gim`` (PSP), ``tim`` (PlayStation TIM), ``tim2`` (PS2 / PSP TIM2),
        ``policenauts_pak``, ``vs_gim`` / ``vs_hf1`` / ``vs_rle`` (Vagrant Story pictures), ``sotn_blocks`` /
        ``sotn_cmp`` (Symphony of the Night VRAM tile blocks and nibble-packed pictures), ``pcx``, ``m2`` (M2 PSB
        pictures), ``is_tex`` (Infinite Space), ``sh3_tex`` (Silent Hill 3 PC `pic.arc` PS2 textures), ``dq9_spr`` (Dragon Quest
        IX), ``png`` (a PNG the build converts itself: a decomp's graphics source, a Unity workspace's texture),
        ``ffta2_efx`` (FFTA2 effect textures), ``mt_tex`` (Capcom MT Framework 3DS TEX), ``pmd_img``
        (Spike Chunsoft 3DS ``.img``), ``ubiart_tex`` (UbiArt ``.tga.ckd`` / ``.png.ckd``), ``jimg`` (Arc System Works ``.jtex``), ``raw``, ``tiles`` (GBA / DS / Saturn character tiles) or ``tilemap``
        (a pattern name map over a cell bank, shown as one picture per screen)); ``path`` -- as
        in ``get_font_sources``; optional ``member`` (a glob inside the archive at ``path``, walking into
        archives inside it: ``a.szs/timg/*.bflim``; an N64 ROM's files are ``#<dmadata index>``); ``params``
        (``compression``, ``file_offset``/``file_size``, ``texture`` and what the format needs -- see
        ``core/texture_formats/sources.py``). Default: the list in ``texture_sources.json`` next to the
        plugin's rules, or none.
        """
        return self._plugin_json_list("texture_sources.json")

    def get_asset_search_roots(self, project_dir: str) -> List[Tuple[str, Optional[str]]]:
        """Where the game's own files for this project can be found on this computer, for the project to copy its
        fonts and textures in (``core/project_assets.py``).

        Each entry is ``(source_root, translation_root_or_None)``: a folder laid out like the project's source
        folder (a candidate ``path`` of ``get_font_sources`` / ``get_texture_sources`` is tried under it), and the
        folder holding the translated copies of the same files, or ``None``. Only folders that exist. Default: none.
        """
        return []

    def _plugin_json_list(self, name: str) -> List[Dict[str, Any]]:
        """The list of objects in the JSON file ``name`` next to the plugin's rules, or []."""
        import os
        import sys
        module = sys.modules.get(self.__class__.__module__)
        folder = os.path.dirname(getattr(module, "__file__", "") or "")
        path = os.path.join(folder, name)
        if not folder or not os.path.isfile(path):
            return []
        try:
            with open(path, encoding="utf-8") as stream:
                sources = json.load(stream)
        except (OSError, ValueError) as error:
            log_debug(f"BaseGameRules: cannot read {path}: {error}")
            return []
        return [entry for entry in sources if isinstance(entry, dict)] if isinstance(sources, list) else []

    def get_default_script_name(self) -> Optional[str]:
        """
        Return the default script file name for this game.
        Override in subclasses if needed (e.g. 'zelda_mc_script.md').
        """
        return None

    def parse_walkthrough_transcript(self, file_path: str) -> List[Dict[str, Any]]:
        """
        Parse game-specific walkthrough transcript text file into structured rooms and dialogue cues.
        Plugins should override this to handle custom separators, chapters, acts, speakers, etc.
        """
        import os
        import re
        from utils.logging_utils import log_warning
        
        transcript_list = []
        if not file_path or not os.path.exists(file_path):
            return transcript_list
            
        try:
            if file_path.lower().endswith(".json"):
                with open(file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        transcript_list = data
                    elif isinstance(data, dict) and "lines" in data:
                        transcript_list = data["lines"]
            elif file_path.lower().endswith(".md"):
                from core.markdown_script_parser import parse_markdown_script
                parsed = parse_markdown_script(file_path)
                transcript_list = parsed.get("dialogues", [])
            else:
                # Highly advanced text parser for structured and GameFAQ scripts
                # Supports standardized [Chapter: ...], {Action: ...}, classical SPEAKER: dialogue, 
                # as well as classic bracketed descriptions and uppercase gutter speakers.
                with open(file_path, "r", encoding="cp1252", errors="replace") as f:
                    lines = f.readlines()
                
                current_chapter = "Foreword"
                last_speaker = "Dialogue/Narrator"
                last_brackets = ""
                open_bracket_action = None

                for idx, line in enumerate(lines):
                    line = line.strip()
                    if not line:
                        if open_bracket_action:
                            last_brackets = " ".join(open_bracket_action).strip()
                            open_bracket_action = None
                        continue

                    if open_bracket_action is not None:
                        if line.endswith("]"):
                            open_bracket_action.append(line[:-1].strip())
                            last_brackets = " ".join(open_bracket_action).strip()
                            open_bracket_action = None
                        else:
                            open_bracket_action.append(line)
                        continue
                    
                    # 1. Detect Wave separators (e.g. ~~~~~~~~~~~~~~~~~~~~~~~~) to split micro-scenes
                    if line.startswith("~") or (len(line) > 5 and all(c == '~' for c in line)):
                        last_brackets = ""
                        continue
                    
                    # 2. Detect Standard Chapter / Location tags (e.g. [Chapter: Prologue])
                    chapter_location_match = re.match(r'^\[(Chapter|Location):\s*(.*)\]$', line)
                    if chapter_location_match:
                        clean_ch = re.sub(r'[^a-zA-Z0-9_\s]', '', chapter_location_match.group(2)).strip()
                        clean_ch = "_".join(clean_ch.split())
                        if len(clean_ch) > 3:
                            current_chapter = clean_ch
                        last_brackets = "" # Reset micro-scene boundary on new chapter
                        continue
                    
                    # 3. Detect Standard Action / Context tags (e.g. {Action: Zelda sighs})
                    action_match = re.match(r'^\{(Action|Context):\s*(.*)\}$', line)
                    if action_match:
                        last_brackets = action_match.group(2).strip()
                        continue

                    # 4. Fallback: Detect classic GameFAQ Chapter / Act changes
                    chapter_match = re.search(r'(Chapter\s+[IVXLCDM\d]+|ACT\s+[A-Z]+|Act\s+[A-Za-z]+)', line)
                    if chapter_match:
                        clean_ch = re.sub(r'[^a-zA-Z0-9_\s]', '', line).strip()
                        clean_ch = "_".join(clean_ch.split())
                        if len(clean_ch) > 3:
                            current_chapter = clean_ch
                        last_brackets = ""
                        continue

                    # 5. Fallback: Detect classic action descriptions in brackets [...]
                    if line.startswith("[") and line.endswith("]"):
                        last_brackets = line[1:-1].strip()
                        continue
                    if line.startswith("["):
                        open_bracket_action = [line[1:].strip()]
                        continue

                    # 6. Detect Standard Inline Speaker dialogue (e.g. "ZELDA: I must find Link.")
                    speaker_dialogue_match = re.match(r'^([A-Z][A-Z\s]+):\s*(.*)$', line)
                    if speaker_dialogue_match:
                        last_speaker = speaker_dialogue_match.group(1).strip()
                        text = speaker_dialogue_match.group(2).strip()
                        context_note = f"Action: {last_brackets}" if last_brackets else ""
                        transcript_list.append({
                            "text": text,
                            "speaker": last_speaker,
                            "timestamp": context_note or f"Scene_{idx}",
                            "room": current_chapter
                        })
                        continue

                    # 7. Fallback: Detect Speaker (Uppercase words on a separate line, e.g. "MIDNA")
                    if line.isupper() and len(line) >= 2 and not line.startswith("ACT") and not line.startswith("CHAPTER") and not line.startswith("VERSION"):
                        last_speaker = line
                        continue

                    # 8. Classic Dialogue lines (fallback for flat text)
                    text = line
                    context_note = f"Action: {last_brackets}" if last_brackets else ""
                    
                    transcript_list.append({
                        "text": text,
                        "speaker": last_speaker,
                        "timestamp": context_note or f"Scene_{idx}",
                        "room": current_chapter
                    })
        except Exception as e:
            log_warning(f"BaseGameRules: Failed to parse transcript: {e}")
            
        return transcript_list

    # ----- Project Manager: roles, platforms, unpacking and build targets -----
    # Every hook below runs on a Project Manager worker thread. It must not create widgets or use ``self.mw``.
    # Report progress and check for cancel only through the callables the host passes in.

    def get_source_roles(self) -> List[Dict[str, str]]:
        """The roles a project's source files can have, as ``[{"id": ..., "label": ...}]``.

        A game with an update or a second disc declares one role per kind of file. The first role is the
        one a single file gets when nothing else is known. Default: one role, ``base``. The host always adds
        ``base``, ``update`` and ``dlc`` after the declared roles; many files may be DLC, and they reach
        ``unpack_sources`` as ``dlc``, ``dlc_2``, ``dlc_3``... (``plugin_facts.paths_of_role``).
        """
        return [{"id": "base", "label": "Base game"}]

    def identify_source(self, path: str) -> Optional[Dict[str, str]]:
        """Recognise one file the user added, from its content (not its name).

        Returns ``{"role": <role id>, "platform": <platform id, or "">}`` (plus ``"libraries": ["oodle"]`` when the
        unpack of this file loads that library, listed in ``unpack_key_consoles``), or None when the file is not
        from this game. Default: None; the user then picks the role and the platform.
        """
        return None

    def get_platforms(self) -> List[Dict[str, str]]:
        """The platforms the game ships on, as ``[{"id": ..., "label": ...}]``.

        Default: the ids listed under ``"platforms"`` in the plugin's ``config.json`` (for example
        ``["3ds", "switch"]``), named from ``plugin_facts.PLATFORM_LABELS``. Every plugin names at least one.
        """
        import sys
        from pathlib import Path

        from core.project_library.plugin_facts import platform_label
        module = sys.modules.get(type(self).__module__)
        config = Path(getattr(module, "__file__", "") or ".").parent / "config.json"
        try:
            ids = json.loads(config.read_text(encoding="utf-8")).get("platforms") or []
        except (OSError, ValueError, AttributeError):
            return []
        return [{"id": str(item), "label": platform_label(str(item))} for item in ids]

    def get_supported_images(self) -> List[Dict[str, str]]:
        """The images this plugin opens, as ``[{"kind", "id", "region", "note"}]`` (core/project_library/supported_images.py).

        Default: the ``"supported_images"`` list of the plugin's ``config.json``. A plugin that opens any file of its
        kind declares ``{"kind": "any"}``; one that opens a game it cannot tell by id declares ``unchecked``. Every
        plugin declares at least one entry (tests/test_architecture/test_supported_images.py).
        """
        import sys
        from pathlib import Path

        from core.project_library.supported_images import normalise
        module = sys.modules.get(type(self).__module__)
        config = Path(getattr(module, "__file__", "") or ".").parent / "config.json"
        try:
            return normalise(json.loads(config.read_text(encoding="utf-8")).get("supported_images"))
        except (OSError, ValueError, AttributeError):
            return []

    def _declared_ids(self, *kinds: str) -> Tuple[str, ...]:
        """The ids this plugin declares for the given kinds (default: every id kind). Detection reads them here."""
        from core.project_library.supported_images import ID_KINDS, ids_of
        return ids_of(self.get_supported_images(), kinds or ID_KINDS)

    def unpack_sources(self, sources: Dict[str, str], target_dir: str,
                       progress: Callable[[int, str], None], is_cancelled: Callable[[], bool]) -> Optional[str]:
        """Unpack the role files into ``target_dir``, an empty folder the host made, and return that folder.

        ``sources`` maps a role id to a file path; a role may be missing. Call ``progress(percent, text)``
        while working. When ``is_cancelled()`` is true, stop and return None. Return None without writing
        anything when the files need no unpacking: the host then uses them as they are. A game image (a disc or
        cartridge image the host recognises) is used as it is only when ``get_file_formats`` claims its extension;
        otherwise the host refuses it and asks for an extracted folder. Default: None.
        """
        return None

    def get_source_subfolder(self) -> Optional[str]:
        """The folder of the unpacked tree that is the project's source root, e.g. ``files/res/Msgus``.

        Use it when the unpacked tree holds more than the game's text, so a new project starts from the folder its
        workspace uses. The path uses ``/`` and is relative to the unpacked folder (or to an extracted folder the user
        added). A game whose platforms lay their files out differently returns a list of such paths: the first that
        exists is the source. The host fails the unpack when none exists. Default: None, the whole unpacked folder is
        the source.
        """
        return None

    def get_build_targets(self) -> List[Dict[str, Any]]:
        """What the game can build, as ``[{"id": ..., "label": ..., "platforms": [...], "kind": ...}]``.

        ``platforms`` lists platform ids; an empty list means every platform. ``kind`` is ``files`` (a folder
        of separate files), ``patch`` (a file that changes the game) or ``layeredfs`` (a mod folder for a
        loader). The Build, Export and Run buttons stay disabled while a game declares no target. Default: none.
        """
        return []

    def unpack_key_consoles(self) -> List[str]:
        """The consoles whose key file this game's unpack reads: any of ``"3ds"``, ``"switch"``, ``"wii"``, and
        ``"oodle"`` for the Oodle core library (a DLL path the user gives once).

        The wizard asks for a console's key file only when a chosen file is encrypted, and only when the game lists that
        console here. A game that unpacks no encrypted image returns none. Default: none.
        """
        return []

    def project_icon(self, project_dir: str) -> Optional[bytes]:
        """A picture of the game for the Project Manager's list: PNG or JPEG bytes, or None. Default: None.

        ``project_dir`` is the folder that holds ``project.uiproj``. Read only what the picture needs. The host
        scales it to 128 px and caches it under the data folder. The call runs on the scan process, not on the
        window's thread, so it may read files but must not create widgets. A user's own ``icon.png`` in that folder
        wins over this hook; a failing hook gives the generated tile.
        """
        return None

    def classify_resource(self, path: str) -> Optional[str]:
        """The Project Manager's kind of one source file: ``"text"``, ``"font"``, ``"texture"`` or ``"other"``.

        Return None to keep the extension rule (the default). ``path`` is the file's full path. The call runs on a
        worker thread and may read the file; a failing hook falls back to the extension rule.
        """
        return None

    def build_target(self, target_id: str, source_dir: str, translation_dir: str, output_dir: str,
                     progress: Callable[[int, str], None], is_cancelled: Callable[[], bool]) -> str:
        """Write the build ``target_id`` into ``output_dir``, an empty folder the host made, and return the
        path of the result (a file or a folder inside ``output_dir``).

        ``source_dir`` is the unpacked source, or the folder of the source files; ``translation_dir`` holds the
        translation files. Raise ``ValueError`` for a target id the game does not declare.
        """
        raise ValueError(f"Unknown build target: {target_id}")
