# Copyright 2026 Innosynch
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
from odoo import _, api, fields, models
from odoo.exceptions import AccessError

from .ai_service import DEFAULT_PROVIDER, PROVIDER_SELECTION, PROVIDERS


class InnosynchAiConnection(models.Model):
    """One AI provider + model + API key. Administrators can add, archive or
    delete connections at any time and decide which user groups may use them."""

    _name = "innosynch.ai.connection"
    _description = "Innosynch AI Connection"
    _order = "sequence, id"

    name = fields.Char(required=True)
    active = fields.Boolean(default=True)
    sequence = fields.Integer(default=10)
    provider = fields.Selection(PROVIDER_SELECTION, required=True, default=DEFAULT_PROVIDER)
    model_name = fields.Char(
        string="Model",
        help="Model identifier of the provider, e.g. gpt-5-mini, claude-opus-5-5, "
             "gemini-3.8-flash, mistral-small-latest or llama3.3.",
    )
    api_key = fields.Char(
        string="API Key", groups="innosynch_ai.group_ai_manager", copy=False,
        help="Stored in the database, readable by AI administrators only.",
    )
    has_api_key = fields.Boolean(compute="_compute_has_api_key")
    base_url = fields.Char(
        string="Base URL",
        help="Only for 'Other (OpenAI-compatible)', e.g. http://localhost:11434/v1 (Ollama), "
             "https://openrouter.ai/api/v1, https://api.groq.com/openai/v1, https://api.deepseek.com",
    )
    group_ids = fields.Many2many(
        "res.groups", "innosynch_ai_connection_group_rel", "connection_id", "group_id",
        string="Allowed Groups",
        help="Only members of these groups may use this connection. "
             "Leave empty to allow every AI user.",
    )
    key_url = fields.Char(compute="_compute_provider_help")
    model_placeholder = fields.Char(compute="_compute_provider_help")
    note = fields.Text()

    @api.depends("provider")
    def _compute_provider_help(self):
        for connection in self:
            info = PROVIDERS.get(connection.provider or DEFAULT_PROVIDER)
            connection.key_url = info["key_url"]
            connection.model_placeholder = info["default_model"] or _("required, e.g. llama3.3")

    def _compute_has_api_key(self):
        for connection in self:
            connection.has_api_key = bool(connection.sudo().api_key)

    @api.onchange("provider")
    def _onchange_provider(self):
        info = PROVIDERS.get(self.provider or DEFAULT_PROVIDER)
        self.model_name = info["default_model"]
        if not self.name or self.name in {p["label"] for p in PROVIDERS.values()}:
            self.name = info["label"]

    # ------------------------------------------------------------------
    def _to_config(self):
        self.ensure_one()
        connection = self.sudo()
        return {
            "provider": connection.provider,
            "api_key": (connection.api_key or "").strip(),
            "model": (connection.model_name or "").strip()
            or PROVIDERS[connection.provider]["default_model"],
            "base_url": (connection.base_url or "").strip(),
            "brand_voice": (self.env["ir.config_parameter"].sudo()
                            .get_param("innosynch_ai.brand_voice") or "").strip(),
            "connection": self,
        }

    def _user_may_use(self, user=None):
        self.ensure_one()
        user = user or self.env.user
        if not user.has_group("innosynch_ai.group_ai_user"):
            return False
        groups = self.sudo().group_ids
        return not groups or bool(groups & user.all_group_ids)

    def _check_user_access(self):
        self.ensure_one()
        if not self.env.user.has_group("innosynch_ai.group_ai_user"):
            raise AccessError(_(
                "You are not allowed to use AI features. Ask your administrator to give you "
                "the access right 'Innosynch AI: User'."))
        if not self._user_may_use():
            raise AccessError(_(
                "You are not allowed to use the AI connection \"%s\". Ask your administrator "
                "to add one of your groups to its allowed groups.", self.sudo().name))

    def action_test_connection(self):
        self.ensure_one()
        answer = self.env["innosynch.ai.service"].generate(
            "Reply with exactly: OK", purpose="test", connection=self,
        )
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "type": "success",
                "title": _("Connection works"),
                "message": _("%(name)s answered: %(answer)s", name=self.name, answer=answer[:80]),
                "sticky": False,
            },
        }
