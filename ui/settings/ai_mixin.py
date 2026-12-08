"""Settings dialog: AI Translation, AI Glossary and Image AI tabs."""
from PyQt6.QtWidgets import (
    QVBoxLayout, QFormLayout, QLineEdit, QHBoxLayout, QComboBox, 
    QPushButton, QGroupBox, QDoubleSpinBox, QSpinBox, QStackedWidget,
    QCheckBox, QWidget, QPlainTextEdit
)
from PyQt6.QtCore import Qt
from core.i18n import tr
from core.texture_formats import image_ai
from core.translation.providers import ANTHROPIC_MODELS
from ui import image_ai_widgets

class SettingsAiMixin:
    """Mixin class for AI Translation and AI Glossary tabs in settings dialog."""

    def on_provider_changed(self, index):
        """Handle the provider changed event."""
        provider_key = self.translation_provider_combo.itemData(index)
        page_index = self.provider_page_map.get(provider_key, 0)
        self.ai_provider_pages.setCurrentIndex(page_index)
        if hasattr(self, 'test_provider_btn'):
            self.test_provider_btn.setEnabled(provider_key != 'disabled')

    def setup_ai_translation_tab(self):
        """Setup ai translation tab."""
        layout = QVBoxLayout(self.ai_translation_tab)
        provider_form = QFormLayout()

        # The preset decides the active provider, so it comes first.
        preset_layout = QHBoxLayout()
        self.translation_preset_combo = QComboBox(self)
        preset_layout.addWidget(self.translation_preset_combo)

        self.new_preset_btn = QPushButton(tr('New Preset'), self)
        self.new_preset_btn.setToolTip(
            tr('<b>New preset</b><br>Click — name a new preset with default settings, then choose its provider, key and model.')
        )
        preset_layout.addWidget(self.new_preset_btn)
        self.save_preset_btn = QPushButton(tr('Save Preset'), self)
        self.save_preset_btn.setToolTip(
            tr('<b>Save preset</b><br>Click — store the current provider, model and parameters under the preset name. Saving with an existing name overwrites it.')
        )
        self.delete_preset_btn = QPushButton(tr('Delete Preset'), self)
        self.delete_preset_btn.setToolTip(
            tr('<b>Delete preset</b><br>Click — remove the preset selected in the drop-down. The provider settings currently in the form stay as they are.')
        )
        preset_layout.addWidget(self.save_preset_btn)
        preset_layout.addWidget(self.delete_preset_btn)

        provider_form.addRow(tr('Preset:'), preset_layout)

        self.target_language_edit = QLineEdit(self)
        self.target_language_edit.setPlaceholderText(tr('e.g. Ukrainian, Spanish, German'))
        provider_form.addRow(tr('Target Language:'), self.target_language_edit)

        provider_layout = QHBoxLayout()
        self.translation_provider_combo = QComboBox(self)
        self.translation_provider_combo.addItem(tr('Disabled'), 'disabled')
        self.translation_provider_combo.addItem(tr('OpenAI Compatible'), 'openai')
        self.translation_provider_combo.addItem(tr('Anthropic'), 'anthropic')
        self.translation_provider_combo.addItem(tr('Ollama Chat'), 'ollama_chat')
        self.translation_provider_combo.addItem(tr('Gemini'), 'gemini')
        self.translation_provider_combo.addItem(tr('Perplexity'), 'perplexity')
        provider_layout.addWidget(self.translation_provider_combo)

        self.test_provider_btn = QPushButton(tr('Test Provider'), self)
        self.test_provider_btn.setToolTip(
            tr('<b>Test provider</b><br>Click — send one tiny request to check the key, model and endpoint.<br>Enabled once a provider is selected; the result appears next to the button.')
        )
        self.test_provider_btn.setEnabled(False)
        provider_layout.addWidget(self.test_provider_btn)

        provider_form.addRow(tr('Active Provider:'), provider_layout)

        self.translation_workers_spin = QSpinBox(self)
        self.translation_workers_spin.setRange(1, 16)
        self.translation_workers_spin.setValue(6)
        self.translation_workers_spin.setToolTip(
            tr('<b>Parallel Requests</b><br>Number of concurrent translation requests sent during batch/chunked translation.<br>Proxies with multi-account rotation (e.g. Gemini Web2API) process requests in parallel.<br>Set to 1 for standard sequential translation.')
        )
        provider_form.addRow(tr('Parallel Requests:'), self.translation_workers_spin)

        # Series sentences (D45): off by default; a sentence of another game is offered only with this on.
        self.series_reuse_check = QCheckBox(tr('Offer sentences translated in other games of the series'), self)
        self.series_reuse_check.setToolTip(
            tr('<b>Series sentences</b><br>Off by default. When on, a sentence that another game of the series translated '
               'is offered in a checkbox list before the AI pass. Nothing is applied until you click Apply selected. '
               'Single terms and names come from the series glossary, not from here.')
        )
        self.series_safe_ticked_check = QCheckBox(tr('Safe matches start ticked'), self)
        self.series_safe_ticked_check.setToolTip(
            tr('<b>Safe matches</b><br>A match with the same English text and speaker, a fitting window and matching tags starts ticked. '
               'A doubtful match always starts unticked.')
        )
        provider_form.addRow(tr(''), self.series_reuse_check)
        provider_form.addRow(tr(''), self.series_safe_ticked_check)

        layout.addLayout(provider_form)

        self.ai_provider_pages = QStackedWidget(self)
        layout.addWidget(self.ai_provider_pages)

        disabled_page = QWidget()
        self.ai_provider_pages.addWidget(disabled_page)

        openai_group = QGroupBox(tr('OpenAI Compatible'), self.ai_translation_tab)
        openai_layout = QFormLayout(openai_group)
        self.openai_api_key_edit = QLineEdit(self)
        self.openai_api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.openai_api_key_edit.setPlaceholderText(tr('Bearer token'))
        openai_layout.addRow(tr('API Key:'), self.openai_api_key_edit)
        self.openai_api_key_env_edit = QLineEdit(self)
        self.openai_api_key_env_edit.setPlaceholderText(tr('OPENAI_API_KEY'))
        openai_layout.addRow(tr('API Key Env Var:'), self.openai_api_key_env_edit)
        self.openai_endpoint_edit = QLineEdit(self)
        self.openai_endpoint_edit.setPlaceholderText(tr('https://api.openai.com/v1 or http://127.0.0.1:8081/v1'))
        openai_layout.addRow(tr('Endpoint:'), self.openai_endpoint_edit)
        self.openai_model_edit = QLineEdit(self)
        self.openai_model_edit.setPlaceholderText(tr('gpt-4o-mini or gemini-3.7-flash'))
        openai_layout.addRow(tr('Model:'), self.openai_model_edit)
        self.openai_temperature_spin = QDoubleSpinBox(self)
        self.openai_temperature_spin.setRange(0.0, 2.0); self.openai_temperature_spin.setDecimals(2); self.openai_temperature_spin.setSingleStep(0.05); self.openai_temperature_spin.setValue(0.0)
        openai_layout.addRow(tr('Temperature:'), self.openai_temperature_spin)
        self.openai_max_tokens_spin = QSpinBox(self)
        self.openai_max_tokens_spin.setRange(0, 200000); self.openai_max_tokens_spin.setSingleStep(100); self.openai_max_tokens_spin.setSpecialValueText("Provider default"); self.openai_max_tokens_spin.setValue(0)
        openai_layout.addRow(tr('Max Output Tokens:'), self.openai_max_tokens_spin)
        self.openai_timeout_spin = QSpinBox(self)
        self.openai_timeout_spin.setRange(1, 600); self.openai_timeout_spin.setSuffix(" s"); self.openai_timeout_spin.setValue(60)
        openai_layout.addRow(tr('Request Timeout:'), self.openai_timeout_spin)
        self.ai_provider_pages.addWidget(openai_group)

        ollama_group = QGroupBox(tr('Ollama Chat API'), self.ai_translation_tab)
        ollama_layout = QFormLayout(ollama_group)
        self.ollama_base_url_edit = QLineEdit(self); self.ollama_base_url_edit.setPlaceholderText(tr('http://localhost:11434')); ollama_layout.addRow(tr('Base URL:'), self.ollama_base_url_edit)
        self.ollama_model_edit = QLineEdit(self); self.ollama_model_edit.setPlaceholderText(tr('llama3')); ollama_layout.addRow(tr('Model:'), self.ollama_model_edit)
        self.ollama_temperature_spin = QDoubleSpinBox(self); self.ollama_temperature_spin.setRange(0.0, 2.0); self.ollama_temperature_spin.setDecimals(2); self.ollama_temperature_spin.setSingleStep(0.05); self.ollama_temperature_spin.setValue(0.0); ollama_layout.addRow(tr('Temperature:'), self.ollama_temperature_spin)
        self.ollama_timeout_spin = QSpinBox(self); self.ollama_timeout_spin.setRange(1, 600); self.ollama_timeout_spin.setSuffix(" s"); self.ollama_timeout_spin.setValue(120); ollama_layout.addRow(tr('Request Timeout:'), self.ollama_timeout_spin)
        self.ollama_keep_alive_edit = QLineEdit(self); self.ollama_keep_alive_edit.setPlaceholderText(tr('e.g. 5m or leave blank')); ollama_layout.addRow(tr('Keep Alive:'), self.ollama_keep_alive_edit)
        self.ai_provider_pages.addWidget(ollama_group)

        gemini_group = QGroupBox(tr('Google Gemini API'), self.ai_translation_tab)
        gemini_layout = QFormLayout(gemini_group)
        self.gemini_base_url_edit = QLineEdit(self)
        self.gemini_base_url_edit.setPlaceholderText(tr('http://127.0.0.1:8081/v1 (or leave empty for Google API)'))
        gemini_layout.addRow(tr('Base URL (optional):'), self.gemini_base_url_edit)
        self.gemini_api_key_edit = QLineEdit(self); self.gemini_api_key_edit.setEchoMode(QLineEdit.EchoMode.Password); self.gemini_api_key_edit.setPlaceholderText(tr('Gemini API Key (optional for local proxy)')); gemini_layout.addRow(tr('API Key:'), self.gemini_api_key_edit)
        self.gemini_model_edit = QLineEdit(self); self.gemini_model_edit.setPlaceholderText(tr('gemini-3.7-flash')); gemini_layout.addRow(tr('Model:'), self.gemini_model_edit)
        self.ai_provider_pages.addWidget(gemini_group)

        perplexity_group = QGroupBox(tr('Perplexity API'), self.ai_translation_tab)
        perplexity_layout = QFormLayout(perplexity_group)
        self.perplexity_api_key_edit = QLineEdit(self)
        self.perplexity_api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.perplexity_api_key_edit.setPlaceholderText(tr('Bearer token'))
        perplexity_layout.addRow(tr('API Key:'), self.perplexity_api_key_edit)
        self.perplexity_base_url_edit = QLineEdit(self)
        self.perplexity_base_url_edit.setPlaceholderText(tr('https://api.perplexity.ai'))
        perplexity_layout.addRow(tr('Base URL:'), self.perplexity_base_url_edit)
        self.perplexity_model_edit = QLineEdit(self)
        self.perplexity_model_edit.setPlaceholderText(tr('sonar-medium-8x7b-chat'))
        perplexity_layout.addRow(tr('Model:'), self.perplexity_model_edit)
        self.perplexity_temperature_spin = QDoubleSpinBox(self)
        self.perplexity_temperature_spin.setRange(0.0, 2.0); self.perplexity_temperature_spin.setDecimals(2); self.perplexity_temperature_spin.setSingleStep(0.05); self.perplexity_temperature_spin.setValue(0.0)
        perplexity_layout.addRow(tr('Temperature:'), self.perplexity_temperature_spin)
        self.perplexity_max_tokens_spin = QSpinBox(self)
        self.perplexity_max_tokens_spin.setRange(0, 200000); self.perplexity_max_tokens_spin.setSingleStep(100); self.perplexity_max_tokens_spin.setSpecialValueText("Provider default"); self.perplexity_max_tokens_spin.setValue(0)
        perplexity_layout.addRow(tr('Max Output Tokens:'), self.perplexity_max_tokens_spin)
        self.perplexity_timeout_spin = QSpinBox(self)
        self.perplexity_timeout_spin.setRange(1, 600); self.perplexity_timeout_spin.setSuffix(" s"); self.perplexity_timeout_spin.setValue(60)
        perplexity_layout.addRow(tr('Request Timeout:'), self.perplexity_timeout_spin)
        self.ai_provider_pages.addWidget(perplexity_group)

        anthropic_group = QGroupBox(tr('Anthropic API'), self.ai_translation_tab)
        anthropic_layout = QFormLayout(anthropic_group)
        self.anthropic_api_key_edit = QLineEdit(self)
        self.anthropic_api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        anthropic_layout.addRow(tr('API Key:'), self.anthropic_api_key_edit)
        self.anthropic_api_key_env_edit = QLineEdit(self)
        anthropic_layout.addRow(tr('API Key Env Var:'), self.anthropic_api_key_env_edit)
        self.anthropic_endpoint_edit = QLineEdit(self)
        anthropic_layout.addRow(tr('Endpoint:'), self.anthropic_endpoint_edit)
        self.anthropic_model_combo = QComboBox(self)
        self.anthropic_model_combo.setEditable(True)
        self.anthropic_model_combo.addItems(ANTHROPIC_MODELS)
        anthropic_layout.addRow(tr('Model:'), self.anthropic_model_combo)
        self.anthropic_max_tokens_spin = QSpinBox(self)
        self.anthropic_max_tokens_spin.setRange(0, 200000); self.anthropic_max_tokens_spin.setSingleStep(100); self.anthropic_max_tokens_spin.setSpecialValueText("Provider default")
        anthropic_layout.addRow(tr('Max Output Tokens:'), self.anthropic_max_tokens_spin)
        self.anthropic_timeout_spin = QSpinBox(self)
        self.anthropic_timeout_spin.setRange(1, 600); self.anthropic_timeout_spin.setSuffix(" s")
        anthropic_layout.addRow(tr('Request Timeout:'), self.anthropic_timeout_spin)
        self.ai_provider_pages.addWidget(anthropic_group)

        self.translation_provider_combo.currentIndexChanged.connect(self.on_provider_changed)
        self.openai_api_key_edit.textChanged.connect(self._refresh_glossary_api_key_from_translation)
        self.openai_api_key_env_edit.textChanged.connect(self._refresh_glossary_api_key_from_translation)
        self.gemini_api_key_edit.textChanged.connect(self._refresh_glossary_api_key_from_translation)
        
        self.edit_prompts_btn = QPushButton(tr('Edit Prompts JSON'), self)
        self.edit_prompts_btn.setToolTip(
            tr('<b>Edit prompts JSON</b><br>Click — edit the raw prompt templates sent to the AI.<br>For a one-off tweak, Ctrl-click AI Translate or AI Variation instead: that opens the prompt editor for a single request without changing these defaults.')
        )
        layout.addWidget(self.edit_prompts_btn)
        layout.addStretch(1)

    def setup_ai_glossary_tab(self):
        """Setup ai glossary tab."""
        layout = QFormLayout(self.ai_glossary_tab)

        self.glossary_provider_combo = QComboBox(self)
        self.glossary_provider_combo.addItems(["OpenAI Compatible", "Ollama", "Gemini"])
        layout.addRow(tr('Provider:'), self.glossary_provider_combo)

        self.glossary_api_key_edit = QLineEdit(self)
        self.glossary_api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.glossary_api_key_edit.setPlaceholderText(tr('Provider API Key'))
        layout.addRow(tr('API Key:'), self.glossary_api_key_edit)

        self.glossary_use_translation_key_checkbox = QCheckBox(tr('Use API key from AI Translation'), self)
        layout.addRow(tr(''), self.glossary_use_translation_key_checkbox)

        self.glossary_model_edit = QLineEdit(self)
        self.glossary_model_edit.setPlaceholderText(tr('e.g., gpt-4o-mini'))
        layout.addRow(tr('Model:'), self.glossary_model_edit)

        self.glossary_chunk_size_spin = QSpinBox(self)
        self.glossary_chunk_size_spin.setRange(1000, 32000)
        self.glossary_chunk_size_spin.setSingleStep(100)
        self.glossary_chunk_size_spin.setSuffix(" chars")
        layout.addRow(tr('Text Chunk Size:'), self.glossary_chunk_size_spin)

        self.glossary_workers_spin = QSpinBox(self)
        self.glossary_workers_spin.setRange(1, 16)
        self.glossary_workers_spin.setToolTip(
            tr("How many glossary requests run at once. A proxy that rotates several accounts serves them in parallel; going wider than the number of accounts only queues the extra threads on an account's cooldown. 1 means the old one-at-a-time build.")
        )
        layout.addRow(tr('Parallel Requests:'), self.glossary_workers_spin)

        self.glossary_retry_delay_spin = QSpinBox(self)
        self.glossary_retry_delay_spin.setRange(0, 600)
        self.glossary_retry_delay_spin.setSuffix(" s")
        self.glossary_retry_delay_spin.setToolTip(
            tr('How long to wait before retrying the entries that failed. When the server sends a Retry-After, that wins over this.')
        )
        layout.addRow(tr('Retry Delay:'), self.glossary_retry_delay_spin)

        self.glossary_use_translation_key_checkbox.stateChanged.connect(self._on_glossary_use_translation_key_changed)
        self.glossary_provider_combo.currentIndexChanged.connect(self._on_glossary_provider_changed)
        self.glossary_api_key_edit.textChanged.connect(self._on_glossary_api_key_changed)

    def _set_glossary_api_key_text(self, value: str) -> None:
        """Internal helper to set the glossary api key text."""
        self._glossary_updating_api_key = True
        try:
            self.glossary_api_key_edit.setText(value or "")
        finally:
            self._glossary_updating_api_key = False

    def _get_translation_credentials_for_glossary(self, provider_name: str) -> dict:
        """Internal helper to get the translation credentials for glossary."""
        providers_cfg = {}
        if isinstance(self.translation_config_snapshot, dict):
            providers_cfg = self.translation_config_snapshot.get('providers', {}) or {}

        if provider_name in ('OpenAI', 'OpenAI Compatible'):
            api_key = self.openai_api_key_edit.text().strip()
            if not api_key:
                api_key = providers_cfg.get('openai', {}).get('api_key', '')

            api_key_env = self.openai_api_key_env_edit.text().strip()
            if not api_key_env:
                api_key_env = providers_cfg.get('openai', {}).get('api_key_env', '')

            return {
                'api_key': api_key,
                'api_key_env': api_key_env
            }

        if provider_name == 'Gemini':
            api_key = self.gemini_api_key_edit.text().strip()
            api_key_env = ''
            gemini_cfg = providers_cfg.get('gemini', {}) or {}
            if not api_key:
                api_key = gemini_cfg.get('api_key', '')
            api_key_env = gemini_cfg.get('api_key_env', '')
            return {
                'api_key': api_key,
                'api_key_env': api_key_env
            }

        return {}

    def _update_glossary_api_key_controls(self, provider_name: str = None) -> None:
        """Internal helper to update the glossary api key controls."""
        provider = provider_name or self.glossary_provider_combo.currentText()
        use_translation = self.glossary_use_translation_key_checkbox.isChecked()
        self.glossary_api_key_edit.setEnabled(not use_translation)

        if use_translation:
            credentials = self._get_translation_credentials_for_glossary(provider)
            self._set_glossary_api_key_text(credentials.get('api_key') or '')
        else:
            manual_value = self._glossary_manual_api_keys.get(provider, '')
            self._set_glossary_api_key_text(manual_value)

    def _refresh_glossary_api_key_from_translation(self, *args):
        """Internal helper to update the glossary api key from translation."""
        if not self.glossary_use_translation_key_checkbox.isChecked():
            return
        provider = self.glossary_provider_combo.currentText()
        if provider in ("OpenAI", "OpenAI Compatible", "Gemini"):
            self._update_glossary_api_key_controls(provider)

    def _on_glossary_use_translation_key_changed(self, state):
        """Internal helper to handle the glossary use translation key changed event."""
        provider = self.glossary_provider_combo.currentText()
        if state == Qt.CheckState.Checked:
            self._glossary_manual_api_keys[provider] = self.glossary_api_key_edit.text().strip()
        self._update_glossary_api_key_controls(provider)

    def _on_glossary_provider_changed(self, index):
        """Internal helper to handle the glossary provider changed event."""
        provider = self.glossary_provider_combo.itemText(index)
        if not provider:
            provider = self.glossary_provider_combo.currentText()
        self._update_glossary_api_key_controls(provider)

    def _on_glossary_api_key_changed(self, text):
        """Internal helper to handle the glossary api key changed event."""
        if self._glossary_updating_api_key:
            return
        if self.glossary_use_translation_key_checkbox.isChecked():
            return
        provider = self.glossary_provider_combo.currentText()
        self._glossary_manual_api_keys[provider] = text.strip()

    def setup_image_ai_tab(self):
        """Image AI tab: the image model the Textures window sends a texture to (``image_ai`` settings)."""
        layout = QFormLayout(self.image_ai_tab)
        self.image_ai_provider_combo = image_ai_widgets.provider_combo(self)
        layout.addRow(tr('Provider:'), self.image_ai_provider_combo)
        self.image_ai_agent = image_ai_widgets.AgentCommand(self)
        layout.addRow(tr('Agent command:'), self.image_ai_agent)
        self.image_ai_model_edit = QLineEdit(self)
        self.image_ai_model_edit.setPlaceholderText(image_ai.DEFAULTS["model"])
        layout.addRow(tr('Model:'), self.image_ai_model_edit)
        self.image_ai_endpoint_edit = QLineEdit(self)
        self.image_ai_endpoint_edit.setPlaceholderText(tr('https://api.openai.com/v1'))
        layout.addRow(tr('Endpoint:'), self.image_ai_endpoint_edit)
        self.image_ai_use_translation_key_checkbox = QCheckBox(tr('Use API key from AI Translation'), self)
        layout.addRow(tr(''), self.image_ai_use_translation_key_checkbox)
        self.image_ai_key_env_edit = QLineEdit(self)
        self.image_ai_key_env_edit.setPlaceholderText(tr('OPENAI_API_KEY'))
        self.image_ai_key_env_edit.setToolTip(
            tr('The environment variable that holds the key. It is used when the AI Translation key is off or empty; the key itself is not saved in the settings.'))
        layout.addRow(tr('API Key Env Var:'), self.image_ai_key_env_edit)
        self.image_ai_prompt_edit = QPlainTextEdit(self)
        layout.addRow(tr('Default prompt:'), self.image_ai_prompt_edit)
        self.image_ai_size_rule_combo = QComboBox(self)
        self.image_ai_size_rule_combo.addItem(tr('Fit: keep the shape, pad with transparency'), tr('fit'))
        self.image_ai_size_rule_combo.addItem(tr('Stretch over the whole canvas'), tr('stretch'))
        self.image_ai_size_rule_combo.setToolTip(
            tr('Image models answer on a few fixed canvases. The texture is put on the closest one, and the answer is scaled back to the texture size.'))
        layout.addRow(tr('Output size rule:'), self.image_ai_size_rule_combo)
        self.image_ai_timeout_spin = QSpinBox(self)
        self.image_ai_timeout_spin.setRange(10, 900)
        self.image_ai_timeout_spin.setSuffix(" s")
        layout.addRow(tr('Request Timeout:'), self.image_ai_timeout_spin)

    def load_image_ai_settings(self, saved) -> None:
        config = image_ai.settings(saved)
        self.image_ai_provider_combo.setCurrentIndex(max(0, self.image_ai_provider_combo.findData(config['provider'])))
        self.image_ai_model_edit.setText(config['model'])
        self.image_ai_endpoint_edit.setText(config['endpoint'])
        self.image_ai_use_translation_key_checkbox.setChecked(bool(config['use_translation_api_key']))
        self.image_ai_key_env_edit.setText(config['api_key_env'])
        self.image_ai_prompt_edit.setPlainText(config['prompt'])
        self.image_ai_size_rule_combo.setCurrentIndex(max(0, self.image_ai_size_rule_combo.findData(config['size_rule'])))
        self.image_ai_timeout_spin.setValue(int(config['timeout']))
        self.image_ai_agent.set_command(config['command'])

    def get_image_ai_settings(self) -> dict:
        return {
            'provider': self.image_ai_provider_combo.currentData(),
            'model': self.image_ai_model_edit.text().strip() or image_ai.DEFAULTS['model'],
            'endpoint': self.image_ai_endpoint_edit.text().strip(),
            'use_translation_api_key': self.image_ai_use_translation_key_checkbox.isChecked(),
            'api_key_env': self.image_ai_key_env_edit.text().strip(),
            'prompt': self.image_ai_prompt_edit.toPlainText().strip() or image_ai.DEFAULT_PROMPT,
            'size_rule': self.image_ai_size_rule_combo.currentData(),
            'timeout': self.image_ai_timeout_spin.value(),
            'command': self.image_ai_agent.command(),
        }