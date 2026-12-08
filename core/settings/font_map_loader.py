"""Load font maps from plugin folders, the custom fonts directory, archives and BFN files."""
from utils.constants import plugins_root, user_plugin_file_or_shipped
import json
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from PyQt6 import QtCore
from utils import app_mode
from utils.logging_utils import log_debug, log_info, log_error, log_warning
from utils.thread_utils import WorkerThread


def _scan_preview_fonts(getter) -> list:
    return [d for d in getter() or [] if isinstance(d, dict) and d.get("preview")]


def _read_translation_map(project_dir: Optional[str], plugin_name: Optional[str]) -> Dict[str, str]:
    """The project's ``translation_map.json`` (else the plugin's), read only: ``{Ukrainian letter: game character}``.

    A BFN font is keyed by the game's own characters; this map lets the translated letters take their widths.
    """
    candidates = []
    if project_dir:
        candidates.append(Path(project_dir) / "translation_map.json")
    if plugin_name:
        candidates.append(user_plugin_file_or_shipped(plugin_name, "translation_map.json"))
    for path in candidates:
        try:
            with path.open("r", encoding="utf-8") as stream:
                loaded = json.load(stream)
        except (OSError, ValueError):
            continue
        if isinstance(loaded, dict):
            return {str(k): str(v) for k, v in loaded.items()}
    return {}


def _prepare_preview_fonts(descriptors: list, project_metadata: Dict[str, Any],
                           translation_map: Optional[Dict[str, str]] = None) -> list:
    """Read preview fonts off the UI thread: extract metadata, build font maps, and cache QImages.

    ``translation_map`` gives a ``bfn`` font the widths of the translated letters (see ``_read_translation_map``).
    """
    from core import font_formats
    from core.bfn_core import BfnCore
    from core.font_formats.sources import resolve
    from PyQt6.QtGui import QImage

    def pil_to_qimage(image):
        rgba = image.convert("RGBA")
        return QImage(rgba.tobytes(), rgba.width, rgba.height, rgba.width * 4, QImage.Format.Format_RGBA8888).copy()

    prepared = []
    for source in resolve(descriptors, project_metadata):
        try:
            raw_bytes = source.read_current()
            if source.format == "bfn":      # the BFN engine, not a font_formats backend
                font = BfnCore()
                font.load(raw_bytes)
                prepared.append((source.font_map or f"{Path(source.name).stem}.json", font.to_font_map(translation_map), font))
                continue
            metadata, sheets = font_formats.extract(source.format, raw_bytes, source.params)
            font_map = font_formats.font_map(metadata)
            font = BfnCore()
            font.metadata = metadata
            font.gly1, font.map1 = metadata.get("GLY1", []), metadata.get("MAP1", [])
            font.wid1, font.inf1 = metadata.get("WID1", []), metadata.get("INF1", [])
            font._qimages_cache = [pil_to_qimage(sheet) for sheet in sheets]
        except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
            log_warning(f"Preview font {source.label}: {exc}")
            continue
        name = source.font_map or f"{Path(source.name).stem}.json"
        prepared.append((name, font_map, font))
    return prepared


class _PreviewScan(WorkerThread):
    """Scans and prepares preview fonts off the UI thread (archive reading, decoding and QImage construction)."""

    done = QtCore.pyqtSignal(object, str, int)  # prepared_fonts, error, generation

    def __init__(self, getter, project_metadata: Dict[str, Any], generation: int,
                 map_source: Tuple[Optional[str], Optional[str]] = (None, None)):
        super().__init__()
        self._getter = getter
        self._project_metadata = dict(project_metadata or {})
        self._generation = generation
        self._map_source = map_source          # (project folder, plugin name) of the translation map

    def run(self):
        try:
            descriptors = _scan_preview_fonts(self._getter)
            prepared = _prepare_preview_fonts(descriptors, self._project_metadata, _read_translation_map(*self._map_source))
            self.done.emit(prepared, "", self._generation)
        except Exception as exc:
            self.done.emit([], str(exc), self._generation)


class _PreviewReceiver(QtCore.QObject):
    """Lives on the UI thread; the queued signal from the scan lands in its slot there."""

    def __init__(self, loader: "FontMapLoader"):
        super().__init__()
        self._loader = loader

    @QtCore.pyqtSlot(object, str, int)
    def on_done(self, descriptors, error, generation):
        self._loader._preview_scan_done(descriptors, error, generation)


class FontMapLoader:
    """Font map loader implementation."""
    def __init__(self, main_window: Any):
        """Initialize a new instance."""
        self.mw = main_window
        self._preview_generation = 0
        self._preview_job: Optional[_PreviewScan] = None
        self._preview_metadata: Dict[str, Any] = {}
        self._receiver: Optional[_PreviewReceiver] = None
        self._after_preview: list = []

    def after_preview_fonts(self, callback) -> None:
        """Call ``callback`` once the plugin's preview fonts are loaded: at once when no load is running.

        A width check that runs before the fonts arrive would measure with a fallback width.
        """
        if self._preview_job is None:
            callback()
        else:
            self._after_preview.append(callback)

    def _run_after_preview(self) -> None:
        """Run the callbacks that waited for the preview fonts."""
        pending, self._after_preview = self._after_preview, []
        for callback in pending:
            callback()

    @property
    def preview_scan_running(self) -> bool:
        """True while the plugin's font descriptors are being read in a worker."""
        return self._preview_job is not None

    def load_all_font_maps(self) -> None:
        """Load all font maps."""
        plugin_name = getattr(self.mw, 'active_game_plugin', None)
        self.mw.font_map = {}
        self.mw.all_font_maps = {}
        
        preserved_bfn = {}
        if hasattr(self.mw, 'all_bfn_fonts') and isinstance(self.mw.all_bfn_fonts, dict):
            preserved_bfn = dict(self.mw.all_bfn_fonts)
        self.mw.all_bfn_fonts = preserved_bfn
        
        self.mw.font_map_overrides = {}
        self.mw.icon_sequences = []

        if not plugin_name:
            log_warning("No active plugin. Character width calculations will use fallback.")
            return

        fonts_dirs = [plugins_root() / plugin_name / "fonts"]
        custom_fonts_path = getattr(self.mw, 'fonts_dir_path', None)
        if custom_fonts_path:
            custom_dir = Path(custom_fonts_path)
            if custom_dir.is_dir():
                fonts_dirs.append(custom_dir)

        for fonts_dir in fonts_dirs:
            if not fonts_dir.is_dir():
                continue
            log_debug(f"Loading all font maps from: {fonts_dir}")
            for font_file in fonts_dir.iterdir():
                if not font_file.is_file():
                    continue
                suffix = font_file.suffix.lower()

                # Check for archives containing fonts
                if suffix in (".arc", ".rarc", ".u8"):
                    try:
                        from core.containers import ContainerManager
                        archive_data = font_file.read_bytes()
                        if ContainerManager.is_supported(archive_data):
                            container = ContainerManager.open(archive_data)
                            if container:
                                for inner_path in container.list_files():
                                    inner_suffix = Path(inner_path).suffix.lower()
                                    if inner_suffix not in (".json", ".bfn"):
                                        continue
                                    try:
                                        inner_bytes = container.read_file(inner_path)
                                        font_key = f"{font_file.name}/{Path(inner_path).name}"
                                        
                                        parsed_map = None
                                        if inner_suffix == ".json":
                                            parsed_map = json.loads(inner_bytes.decode('utf-8'))
                                            if "signature" in parsed_map and parsed_map["signature"] == "FFNT":
                                                parsed_map = self._parse_new_font_format(parsed_map)
                                        elif inner_suffix == ".bfn":
                                            from core.bfn_core import BfnCore
                                            bfn = BfnCore()
                                            bfn.load(inner_bytes)
                                            self.mw.all_bfn_fonts[font_key] = bfn
                                            
                                            # Load translation_map from active plugin if available
                                            translation_map = None
                                            project_dir = None
                                            if self.mw and hasattr(self.mw, 'project_manager') and self.mw.project_manager:
                                                project_dir = self.mw.project_manager.project_dir
                                            
                                            mapping_path = None
                                            if project_dir:
                                                proj_map_path = Path(project_dir) / 'translation_map.json'
                                                if not proj_map_path.exists():
                                                    try:
                                                        plugin_map = user_plugin_file_or_shipped(plugin_name, 'translation_map.json')
                                                        if plugin_map.exists():
                                                            import shutil
                                                            shutil.copy2(plugin_map, proj_map_path)
                                                            log_info(f"Copied translation_map.json to project: {proj_map_path}")
                                                        else:
                                                            with proj_map_path.open('w', encoding='utf-8') as f:
                                                                f.write("{}")
                                                    except Exception as e:
                                                        log_warning(f"Failed to copy/create translation_map.json in project: {e}")
                                                mapping_path = proj_map_path
                                            else:
                                                mapping_path = user_plugin_file_or_shipped(plugin_name, 'translation_map.json')
                                                
                                            if mapping_path and mapping_path.exists():
                                                try:
                                                    with mapping_path.open('r', encoding='utf-8') as f:
                                                        translation_map = json.load(f)
                                                except Exception as e:
                                                    log_warning(f"Could not load translation mapping for BFN metrics: {e}")
                                            
                                            parsed_map = bfn.to_font_map(translation_map)
                                            
                                        if parsed_map is not None:
                                            self.mw.all_font_maps[font_key] = parsed_map
                                            log_debug(f"Successfully loaded font map '{font_key}' from archive '{font_file.name}'.")
                                    except Exception as e:
                                        log_error(f"Error reading or parsing font map '{inner_path}' from archive '{font_file.name}': {e}", exc_info=True)
                    except Exception as e:
                        log_error(f"Error processing archive file '{font_file.name}': {e}", exc_info=True)
                    continue

                if suffix not in (".json", ".bfn"):
                    continue
    
                try:
                    if suffix == ".json":
                        with font_file.open('r', encoding='utf-8') as f:
                            raw_font_data = json.load(f)
        
                        if "signature" in raw_font_data and raw_font_data["signature"] == "FFNT":
                            parsed_map = self._parse_new_font_format(raw_font_data)
                        else:
                            parsed_map = raw_font_data
                    elif suffix == ".bfn":
                        from core.bfn_core import BfnCore
                        bfn = BfnCore()
                        bfn.load_file(str(font_file))
                        self.mw.all_bfn_fonts[font_file.name] = bfn
                        
                        # Load translation_map from active plugin if available
                        translation_map = None
                        project_dir = None
                        if self.mw and hasattr(self.mw, 'project_manager') and self.mw.project_manager:
                            project_dir = self.mw.project_manager.project_dir
                        
                        mapping_path = None
                        if project_dir:
                            proj_map_path = Path(project_dir) / 'translation_map.json'
                            if not proj_map_path.exists():
                                try:
                                    plugin_map = user_plugin_file_or_shipped(plugin_name, 'translation_map.json')
                                    if plugin_map.exists():
                                        import shutil
                                        shutil.copy2(plugin_map, proj_map_path)
                                        log_info(f"Copied translation_map.json to project: {proj_map_path}")
                                    else:
                                        with proj_map_path.open('w', encoding='utf-8') as f:
                                            f.write("{}")
                                except Exception as e:
                                    log_warning(f"Failed to copy/create translation_map.json in project: {e}")
                            mapping_path = proj_map_path
                        else:
                            mapping_path = user_plugin_file_or_shipped(plugin_name, 'translation_map.json')
                            
                        if mapping_path and mapping_path.exists():
                            try:
                                with mapping_path.open('r', encoding='utf-8') as f:
                                    translation_map = json.load(f)
                            except Exception as e:
                                log_warning(f"Could not load translation mapping for BFN metrics: {e}")
                                
                        parsed_map = bfn.to_font_map(translation_map)
                    
                    self.mw.all_font_maps[font_file.name] = parsed_map
                    log_debug(f"Successfully loaded font map '{font_file.name}'.")
    
                except Exception as e:
                    log_error(f"Error reading or parsing font map file '{font_file.name}': {e}.", exc_info=True)

        # Width maps the font editor wrote for the game's own fonts (core/font_formats); a map with
        # the name of one the plugin ships replaces it.
        pm = getattr(self.mw, 'project_manager', None)
        project_maps = Path(pm.project_dir) / "font_maps" if pm and getattr(pm, 'project_dir', None) else None
        self._editor_map_names = set()
        if project_maps is not None and project_maps.is_dir():
            for map_file in sorted(project_maps.glob("*.json")):
                self._editor_map_names.add(map_file.name)
                try:
                    with map_file.open('r', encoding='utf-8') as f:
                        self.mw.all_font_maps[map_file.name] = json.load(f)
                except (OSError, ValueError) as e:
                    log_warning(f"Could not read the font editor's width map '{map_file}': {e}")
        self._load_preview_fonts(pm)

        # Dynamically load BFN fonts from all active project blocks (including inside archives)
        if pm and pm.project:
            for block in pm.project.blocks:
                is_archive_member = block.metadata.get('is_archive_member', False)
                if is_archive_member:
                    archive_rel_path = block.metadata.get('archive_rel_path', '')
                    inner_file_name = block.metadata.get('archive_file_name', '')
                    if inner_file_name.lower().endswith(".bfn"):
                        try:
                            from core.containers import ContainerManager
                            container = pm.get_archive_container(archive_rel_path, is_translation=False)
                            if container:
                                bfn_bytes = container.read_file(inner_file_name)
                                if bfn_bytes:
                                    from core.bfn_core import BfnCore
                                    bfn = BfnCore()
                                    bfn.load(bfn_bytes)
                                    # Add to cache with both inner file name and archive-prefixed key
                                    self.mw.all_bfn_fonts[inner_file_name] = bfn
                                    font_key = f"{Path(archive_rel_path).name}/{inner_file_name}"
                                    self.mw.all_bfn_fonts[font_key] = bfn
                        except Exception as exc:
                            log_debug(f"font_map_loader.FontMapLoader.load_all_font_maps: ignored {exc!r}")
                else:
                    source_file = getattr(block, 'source_file', '')
                    if source_file and source_file.lower().endswith(".bfn"):
                        try:
                            src_abs = pm.get_absolute_path(source_file, is_translation=False)
                            if Path(src_abs).is_file():
                                from core.bfn_core import BfnCore
                                bfn = BfnCore()
                                bfn.load_file(str(src_abs))
                                self.mw.all_bfn_fonts[Path(source_file).name] = bfn
                        except Exception as exc:
                            log_debug(f"font_map_loader.FontMapLoader.load_all_font_maps: ignored {exc!r}")

        default_font_filename = getattr(self.mw, 'default_font_file', None)
        if default_font_filename and default_font_filename in self.mw.all_font_maps:
            self.mw.font_map = self.mw.all_font_maps[default_font_filename]
            log_debug(f"Set default font_map to '{default_font_filename}'.")
        elif self.mw.all_font_maps:
            first_font = next(iter(self.mw.all_font_maps))
            self.mw.font_map = self.mw.all_font_maps[first_font]
            log_info(f"Default font file not found, using first available font as default: '{first_font}'.")
        else:
            log_warning("No font maps loaded for the plugin.")

        overrides = self._load_font_overrides(plugin_name)
        if overrides:
            self._apply_font_overrides(overrides)
        self.update_icon_sequences_cache()
        self.refresh_icon_highlighting()
        if hasattr(self.mw, 'ui_updater') and hasattr(self.mw.ui_updater, 'update_preview_visibility'):
            self.mw.ui_updater.update_preview_visibility()

    def _load_preview_fonts(self, pm: Any) -> None:
        """Game fonts the plugin marks ``"preview": true`` in ``get_font_sources``, read from the project's own files
        (the translation copy when there is one): their width map, unless the font editor already wrote one with
        that name, and their glyphs for the bitmap preview, under the ``font_map`` name."""
        rules = getattr(self.mw, 'current_game_rules', None)
        getter = getattr(rules, 'get_font_sources', None)
        project = getattr(pm, 'project', None) if pm else None
        if not callable(getter) or project is None:
            return
        # Background worker prepares the preview fonts off the UI thread to keep the interface responsive.
        self._preview_generation += 1
        self._after_preview = []         # callbacks of an earlier load belong to a project that is gone
        self._preview_metadata = dict(getattr(project, 'metadata', {}) or {})
        map_source = (getattr(pm, 'project_dir', None), getattr(self.mw, 'active_game_plugin', None))
        if app_mode.headless:
            # No event loop here: the scan runs in place, and load_all_font_maps refreshes the rest afterwards.
            try:
                descriptors = _scan_preview_fonts(getter)
                prepared = _prepare_preview_fonts(descriptors, self._preview_metadata, _read_translation_map(*map_source))
            except Exception as exc:
                log_warning(f"Font sources of the plugin: {exc}")
                return
            if prepared:
                self._apply_preview_fonts(prepared)
            return
        if self._receiver is None:
            self._receiver = _PreviewReceiver(self)
        status_bar = getattr(self.mw, 'statusBar', None)
        if callable(status_bar):
            sb = status_bar()
            if sb and hasattr(sb, 'showMessage'):
                from core.i18n import tr
                sb.showMessage(tr("Loading preview fonts..."))
        job = _PreviewScan(getter, self._preview_metadata, self._preview_generation, map_source)
        job.done.connect(self._receiver.on_done)
        self._preview_job = job
        job.start()

    def _preview_scan_done(self, prepared: list, error: str, generation: int) -> None:
        """The prepared preview fonts arrived (on the UI thread). A result of an older load or closed project is dropped."""
        if generation != self._preview_generation:
            return
        self._preview_job = None
        try:
            self._apply_scan_result(prepared, error)
        finally:
            self._run_after_preview()

    def _apply_scan_result(self, prepared: list, error: str) -> None:
        """Show the load result: the status bar, the font maps and the preview."""
        status_bar = getattr(self.mw, 'statusBar', None)
        if callable(status_bar):
            sb = status_bar()
            if sb and hasattr(sb, 'clearMessage'):
                sb.clearMessage()
        if error:
            log_warning(f"Font sources of the plugin: {error}")
            if callable(status_bar):
                sb = status_bar()
                if sb and hasattr(sb, 'showMessage'):
                    from core.i18n import tr
                    sb.showMessage(tr("Failed to load preview fonts: {error}").replace("{error}", str(error)), 5000)
            return
        # If the project was closed while the worker was running, ignore the results.
        pm = getattr(self.mw, 'project_manager', None)
        if pm is not None and getattr(pm, 'project', None) is None:
            return
        if not prepared:
            return
        self._apply_preview_fonts(prepared)
        # Same tail as load_all_font_maps: the preview fonts can change the icon cache and the preview.
        self.update_icon_sequences_cache()
        self.refresh_icon_highlighting()
        if hasattr(self.mw, 'ui_updater') and hasattr(self.mw.ui_updater, 'update_preview_visibility'):
            self.mw.ui_updater.update_preview_visibility()

    def _apply_preview_fonts(self, prepared: list) -> None:
        """Apply prepared preview fonts into all_font_maps and all_bfn_fonts."""
        for item in prepared or []:
            if isinstance(item, tuple) and len(item) == 3:
                name, font_map, font = item
                # The map read from the font itself wins over one the plugin ships (it can be older than the font
                # and lack letters the translation added); only a map the font editor wrote stays.
                if name not in getattr(self, "_editor_map_names", ()):
                    self.mw.all_font_maps[name] = font_map
                self.mw.all_bfn_fonts[name] = font

        # The current map may be no font yet: only the width overrides, or a map that is none of the loaded
        # fonts (no font file was there before the scan). Then take the plugin's default font, else the first
        # one, as load_all_font_maps does; a font the user already has stays.
        maps = self.mw.all_font_maps
        overrides = getattr(self.mw, 'font_map_overrides', None) or {}
        current = getattr(self.mw, "font_map", None) or {}
        holds_only_overrides = all(key in overrides for key in current)
        if maps and (holds_only_overrides or not any(current is font_map for font_map in maps.values())):
            default_name = getattr(self.mw, 'default_font_file', None)
            self.mw.font_map = maps[default_name if default_name in maps else next(iter(maps))]
        if overrides:
            self._apply_font_overrides(overrides)

    def _parse_new_font_format(self, font_data: Dict[str, Any]) -> Dict[str, Dict[str, int]]:
        """Parses the new font format and returns a font_map."""
        font_map = {}
        if not isinstance(font_data, dict) or "glyphs" not in font_data:
            return font_map
        for glyph_info in font_data["glyphs"]:
            char = glyph_info.get("char")
            width_info = glyph_info.get("width")
            if char and isinstance(width_info, dict) and "char" in width_info:
                font_map[char] = {"width": width_info["char"]}
        return font_map

    def _load_font_overrides(self, plugin_name: Optional[str]) -> Dict[str, dict]:
        """Internal helper to load font overrides."""
        overrides: Dict[str, dict] = {}
        if not plugin_name: return overrides
        override_path = user_plugin_file_or_shipped(plugin_name, 'font_map.json')
        if not override_path.is_file():
            override_path = plugins_root() / 'common' / 'defaults' / 'font_map.json'
        if not override_path.is_file(): return overrides

        try:
            with override_path.open('r', encoding='utf-8') as f:
                raw_data = json.load(f)
            if isinstance(raw_data, dict):
                for key, value in raw_data.items():
                    if isinstance(key, str) and isinstance(value, dict):
                        width = value.get('width')
                        if isinstance(width, (int, float)):
                            overrides[key] = {'width': int(width)}
            log_debug(f"Loaded {len(overrides)} font override entries from '{override_path}'.")
        except Exception as exc:
            log_error(f"Failed to read font override map '{override_path}': {exc}", exc_info=True)
        return overrides

    def _apply_font_overrides(self, overrides: Dict[str, dict]) -> None:
        """Internal helper to apply font overrides."""
        if not overrides: return
        if not hasattr(self.mw, 'font_map') or self.mw.font_map is None:
            self.mw.font_map = {}

        for font_map in self.mw.all_font_maps.values():
            if isinstance(font_map, dict):
                for key, data in overrides.items():
                    font_map[key] = dict(data)

        for key, data in overrides.items():
            self.mw.font_map[key] = dict(data)

        setattr(self.mw, 'font_map_overrides', overrides)
        self.update_icon_sequences_cache()
        self.refresh_icon_highlighting()

    def refresh_icon_highlighting(self) -> None:
        """Update the icon highlighting."""
        editors = []
        for attr in ('original_text_edit', 'edited_text_edit', 'preview_text_edit'):
            editor = getattr(self.mw, attr, None)
            if editor and hasattr(editor, 'highlighter') and editor.highlighter:
                editors.append(editor.highlighter)
        for highlighter in editors:
            if hasattr(highlighter, '_invalidate_icon_cache'):
                highlighter._invalidate_icon_cache()
            highlighter.rehighlight()

    def update_icon_sequences_cache(self) -> None:
        """Update the icon sequences cache."""
        sequences = set()
        all_maps = getattr(self.mw, 'all_font_maps', {}) or {}
        if isinstance(all_maps, dict):
            for font_map in all_maps.values():
                if isinstance(font_map, dict):
                    for key, value in font_map.items():
                        if isinstance(key, str) and len(key) > 1 and isinstance(value, dict) and 'width' in value:
                            sequences.add(key)
        
        current_map = getattr(self.mw, 'font_map', {})
        if isinstance(current_map, dict):
            for key, value in current_map.items():
                if isinstance(key, str) and len(key) > 1 and isinstance(value, dict) and 'width' in value:
                    sequences.add(key)
                    
        self.mw.icon_sequences = sorted(sequences, key=len, reverse=True)
