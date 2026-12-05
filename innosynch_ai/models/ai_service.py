# Copyright 2026 Innosynch
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
"""Provider-neutral AI client.

Every feature of the module calls ``env["innosynch.ai.service"].generate(...)``.
Provider, model and API key come from an ``innosynch.ai.connection`` record.
Settings > Innosynch AI decides which connection handles which feature; API
keys are readable by AI administrators only.

All providers are called over plain HTTPS with ``requests`` (already shipped
with Odoo), so the module needs no extra Python packages.
"""

import json
import logging
import re
import time

import requests

from odoo import _, api, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

TIMEOUT = 120

PROVIDERS = {
    "gemini": {
        "label": "Google Gemini",
        "default_model": "gemini-3.8-flash",
        "key_url": "https://aistudio.google.com/apikey",
    },
    "openai": {
        "label": "OpenAI (ChatGPT)",
        "default_model": "gpt-5-mini",
        "key_url": "https://platform.openai.com/api-keys",
    },
    "anthropic": {
        "label": "Anthropic Claude",
        "default_model": "claude-opus-5-5",
        "key_url": "https://platform.claude.com/settings/keys",
    },
    "mistral": {
        "label": "Mistral AI (EU)",
        "default_model": "mistral-small-latest",
        "key_url": "https://console.mistral.ai/api-keys",
    },
    "custom": {
        "label": "Other (OpenAI-compatible: Ollama, OpenRouter, Groq, DeepSeek, ...)",
        "default_model": "",
        "key_url": "https://github.com/ollama/ollama/blob/main/docs/openai.md",
    },
}
RETRY_STATUS = {500, 502, 503, 504, 529}
RETRIES = 2
PROVIDER_SELECTION = [(code, info["label"]) for code, info in PROVIDERS.items()]
DEFAULT_PROVIDER = "gemini"

# Claude models that accept output_config.effort / server-side refusal fallbacks
ANTHROPIC_EFFORT_PREFIXES = ("claude-opus-5", "claude-sonnet-5", "claude-haiku-5", "claude-fable-5")
ANTHROPIC_FALLBACK_MODELS = {
    "claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5", "claude-fable-5-1", "claude-fable-5-2",
}

BASE_SYSTEM_PROMPT = (
    "You are a writing assistant built into the Odoo ERP of the company \"{company}\". "
    "Write clear, correct, natural text that a native speaker would write. "
    "Never invent technical specifications, certifications, prices, delivery times "
    "or legal claims that are not present in the input."
)


class InnosynchAiService(models.AbstractModel):
    _name = "innosynch.ai.service"
    _description = "Innosynch AI Service"

    # ------------------------------------------------------------------
    # Which connection handles which feature
    # ------------------------------------------------------------------
    @api.model
    def _get_connection(self, purpose):
        """Connection chosen in Settings for this feature, else the default one,
        else the first active connection the current user may use."""
        icp = self.env["ir.config_parameter"].sudo()
        Connection = self.env["innosynch.ai.connection"].sudo()
        for param in (f"innosynch_ai.connection_{purpose}_id", "innosynch_ai.default_connection_id"):
            value = icp.get_param(param)
            if value and value.isdigit():
                connection = Connection.browse(int(value)).exists()
                if connection and connection.active:
                    return connection.sudo(False)
        for connection in Connection.search([]):
            if connection.sudo(False)._user_may_use():
                return connection.sudo(False)
        raise UserError(_(
            "No AI connection is set up yet.\n\n"
            "An administrator can add one in Sales > Configuration > Innosynch AI > Connections."
        ))

    @api.model
    def _system_prompt(self, config, extra=None):
        prompt = BASE_SYSTEM_PROMPT.format(company=self.env.company.name)
        if config.get("brand_voice"):
            prompt += f"\nBrand voice and style rules of the company: {config['brand_voice']}"
        if extra:
            prompt += "\n" + extra
        return prompt

    @api.model
    def lang_label(self, code):
        """Human-readable language name for prompts, e.g. 'German / Deutsch (de_DE)'."""
        lang = self.env["res.lang"]._lang_get(code)
        return f"{lang.name} ({code})" if lang else code

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    @api.model
    def generate(self, prompt, system=None, purpose="other", record=None,
                 json_mode=False, connection=None):
        """Send one prompt to the configured provider and return the answer text.

        :param prompt: user prompt
        :param system: optional extra system instructions
        :param purpose: short code stored in the usage log
        :param record: optional record the call is about (stored in the log)
        :param json_mode: ask the provider for a JSON answer
        :param connection: optional innosynch.ai.connection, else the one chosen
                           in Settings for this purpose
        """
        connection = connection or self._get_connection(purpose)
        connection._check_user_access()
        config = connection._to_config()
        provider = config["provider"]
        if provider == "custom":
            if not config.get("base_url") or not config["model"]:
                raise UserError(_(
                    "The AI connection \"%(name)s\" needs a Base URL and a model name.\n\nExamples:\n"
                    "Ollama: http://localhost:11434/v1 with model llama3.3\n"
                    "OpenRouter: https://openrouter.ai/api/v1 with model mistralai/mistral-small",
                    name=connection.sudo().name,
                ))
        elif not config["api_key"]:
            raise UserError(_(
                "The AI connection \"%(name)s\" has no API key.\n\n"
                "An administrator can add it in Sales > Configuration > Innosynch AI > Connections.\n"
                "Get a key here: %(url)s",
                name=connection.sudo().name, url=PROVIDERS[provider]["key_url"],
            ))
        system_prompt = self._system_prompt(config, system)
        started = time.monotonic()
        try:
            text, usage = getattr(self, f"_call_{provider}")(config, system_prompt, prompt, json_mode)
        except UserError as exc:
            self._log_call(config, purpose, record, started, error=str(exc))
            raise
        self._log_call(config, purpose, record, started, usage=usage)
        return text.strip()

    @api.model
    def generate_json(self, prompt, system=None, purpose="other", record=None):
        text = self.generate(prompt, system=system, purpose=purpose, record=record, json_mode=True)
        return self.parse_json(text)

    @staticmethod
    def parse_json(text):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start == -1 or end == -1:
            raise UserError(_("The AI answer was not valid JSON:\n%s", text[:500]))
        try:
            return json.loads(cleaned[start:end + 1])
        except ValueError as exc:
            raise UserError(_("The AI answer was not valid JSON:\n%s", text[:500])) from exc

    # ------------------------------------------------------------------
    # Logging (never stores prompt or answer text)
    # ------------------------------------------------------------------
    @api.model
    def _log_call(self, config, purpose, record, started, usage=None, error=None):
        usage = usage or {}
        vals = {
            "connection_id": config["connection"].id,
            "provider": config["provider"],
            "model_name": config["model"],
            "purpose": purpose,
            "res_model": record._name if record else False,
            "res_id": record.id if record else False,
            "user_id": self.env.uid,
            "tokens_in": usage.get("in", 0),
            "tokens_out": usage.get("out", 0),
            "duration_ms": int((time.monotonic() - started) * 1000),
            "state": "error" if error else "done",
            "error_message": error and error[:1000],
        }
        if error:
            # The failing transaction is rolled back, so write errors in their own cursor.
            try:
                with self.env.registry.cursor() as cr:
                    # The connection may not be committed yet (e.g. created in the same request).
                    cr.execute("SELECT 1 FROM innosynch_ai_connection WHERE id = %s",
                               [vals["connection_id"] or 0])
                    if not cr.fetchone():
                        vals["connection_id"] = False
                    self.env(cr=cr)["innosynch.ai.log"].sudo().create(vals)
            except Exception:  # pylint: disable=broad-except
                _logger.exception("Could not write AI error log")
        else:
            self.env["innosynch.ai.log"].sudo().create(vals)

    # ------------------------------------------------------------------
    # HTTP helpers
    # ------------------------------------------------------------------
    @api.model
    def _post(self, config, url, headers, payload):
        label = PROVIDERS[config["provider"]]["label"]
        for attempt in range(RETRIES + 1):
            try:
                response = requests.post(url, headers=headers, json=payload, timeout=TIMEOUT)
            except requests.Timeout as exc:
                raise UserError(_("%s did not answer within %s seconds. Please try again.", label, TIMEOUT)) from exc
            except requests.RequestException as exc:
                raise UserError(_("Could not reach %(provider)s: %(error)s", provider=label, error=exc)) from exc
            # Temporary overload at the provider: wait a little and try again.
            if response.status_code not in RETRY_STATUS or attempt == RETRIES:
                break
            _logger.info("%s returned %s, retrying", label, response.status_code)
            time.sleep(2 * (attempt + 1))

        if response.status_code == 200:
            return response.json()

        detail = self._error_detail(response)
        _logger.warning("%s error %s: %s", label, response.status_code, detail)
        if response.status_code in (401, 403):
            msg = _("%(provider)s rejected the API key. Check the key of the AI connection.")
        elif response.status_code == 404:
            msg = _("%(provider)s does not know the model \"%(model)s\". "
                    "Check the model name of the AI connection.")
        elif response.status_code == 429:
            msg = _("%(provider)s rate limit or quota reached. Wait a moment or check your "
                    "plan and billing at the provider.")
        else:
            msg = _("%(provider)s returned an error (HTTP %(status)s).")
        raise UserError(
            msg % {"provider": label, "model": config["model"], "status": response.status_code}
            + "\n\n" + detail
        )

    @staticmethod
    def _error_detail(response):
        try:
            data = response.json()
        except ValueError:
            return response.text[:300]
        if isinstance(data, list) and data:
            data = data[0]
        error = data.get("error", data) if isinstance(data, dict) else data
        if isinstance(error, dict):
            return str(error.get("message") or error)[:300]
        return str(error)[:300]

    # ------------------------------------------------------------------
    # Providers
    # ------------------------------------------------------------------
    @api.model
    def _call_openai(self, config, system_prompt, prompt, json_mode):
        payload = {
            "model": config["model"],
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            "max_completion_tokens": 16000,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        data = self._post(
            config, "https://api.openai.com/v1/chat/completions",
            {"Authorization": f"Bearer {config['api_key']}"}, payload,
        )
        return self._parse_chat_completion(config, data)

    @api.model
    def _call_mistral(self, config, system_prompt, prompt, json_mode):
        payload = {
            "model": config["model"],
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            "max_tokens": 16000,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        data = self._post(
            config, "https://api.mistral.ai/v1/chat/completions",
            {"Authorization": f"Bearer {config['api_key']}"}, payload,
        )
        return self._parse_chat_completion(config, data)

    @api.model
    def _call_custom(self, config, system_prompt, prompt, json_mode):
        """Any server speaking the OpenAI chat-completions format.

        Works with Ollama, LM Studio, vLLM, OpenRouter, Groq, DeepSeek, Together and
        others. The API key is optional (a local Ollama needs none). JSON answers are
        requested in the prompt only, because not every server supports response_format.
        """
        url = config["base_url"].rstrip("/")
        if not url.endswith("/chat/completions"):
            url += "/chat/completions"
        headers = {"Authorization": f"Bearer {config['api_key']}"} if config["api_key"] else {}
        payload = {
            "model": config["model"],
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            "max_tokens": 16000,
        }
        return self._parse_chat_completion(config, self._post(config, url, headers, payload))

    @api.model
    def _parse_chat_completion(self, config, data):
        try:
            choice = data["choices"][0]
            text = choice["message"]["content"] or ""
        except (KeyError, IndexError, TypeError) as exc:
            raise UserError(_("Unexpected answer from the AI provider: %s", str(data)[:300])) from exc
        if not text.strip():
            raise UserError(_("The AI returned an empty answer (finish reason: %s).",
                              choice.get("finish_reason")))
        usage = data.get("usage") or {}
        return text, {"in": usage.get("prompt_tokens", 0), "out": usage.get("completion_tokens", 0)}

    @api.model
    def _call_gemini(self, config, system_prompt, prompt, json_mode):
        generation = {"maxOutputTokens": 16000}
        if json_mode:
            generation["responseMimeType"] = "application/json"
        if config["model"].startswith("gemini-3"):
            # Short business texts do not need deep reasoning: much faster answers.
            generation["thinkingConfig"] = {"thinkingLevel": "low"}
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": generation,
        }
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{config['model']}:generateContent"
        data = self._post(config, url, {"x-goog-api-key": config["api_key"]}, payload)
        candidates = data.get("candidates") or []
        if not candidates:
            reason = (data.get("promptFeedback") or {}).get("blockReason", "unknown")
            raise UserError(_("Gemini returned no answer (reason: %s).", reason))
        parts = (candidates[0].get("content") or {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        if not text.strip():
            raise UserError(_("Gemini returned an empty answer (finish reason: %s).",
                              candidates[0].get("finishReason")))
        usage = data.get("usageMetadata") or {}
        return text, {"in": usage.get("promptTokenCount", 0), "out": usage.get("candidatesTokenCount", 0)}

    @api.model
    def _call_anthropic(self, config, system_prompt, prompt, json_mode):
        model = config["model"]
        headers = {
            "x-api-key": config["api_key"],
            "anthropic-version": "2026-10-21",
        }
        payload = {
            "model": model,
            "max_tokens": 16000,
            "system": system_prompt,
            "messages": [{"role": "user", "content": prompt}],
        }
        if model.startswith(ANTHROPIC_EFFORT_PREFIXES):
            # Short business texts do not need deep reasoning: faster and cheaper.
            payload["output_config"] = {"effort": "low"}
        if model in ANTHROPIC_FALLBACK_MODELS:
            # If a safety classifier declines, let the API retry on a suitable model.
            headers["anthropic-beta"] = "server-side-fallback-2026-07-01"
            payload["fallbacks"] = "default"
        data = self._post(config, "https://api.anthropic.com/v1/messages", headers, payload)
        if data.get("stop_reason") == "refusal":
            raise UserError(_("Claude declined this request. Please rephrase the input and try again."))
        text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        if not text.strip():
            raise UserError(_("Claude returned an empty answer (stop reason: %s).", data.get("stop_reason")))
        usage = data.get("usage") or {}
        return text, {"in": usage.get("input_tokens", 0), "out": usage.get("output_tokens", 0)}
