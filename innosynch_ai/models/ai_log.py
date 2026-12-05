# Copyright 2026 Innosynch
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
from odoo import api, fields, models

from .ai_service import PROVIDER_SELECTION

PURPOSE_SELECTION = [
    ("product_text", "Product text"),
    ("translate", "Translation"),
    ("order_summary", "Order summary"),
    ("order_email", "Customer e-mail draft"),
    ("test", "Connection test"),
    ("other", "Other"),
]


class InnosynchAiLog(models.Model):
    """One row per AI request. Stores usage metadata only, never prompt or answer text."""

    _name = "innosynch.ai.log"
    _description = "Innosynch AI Usage Log"
    _order = "id desc"
    _rec_name = "purpose"

    user_id = fields.Many2one("res.users", string="User", readonly=True, index=True)
    connection_id = fields.Many2one("innosynch.ai.connection", string="Connection",
                                    readonly=True, ondelete="set null", context={"active_test": False})
    provider = fields.Selection(PROVIDER_SELECTION, readonly=True)
    model_name = fields.Char(string="Model", readonly=True)
    purpose = fields.Selection(PURPOSE_SELECTION, readonly=True)
    res_model = fields.Char(string="Document Model", readonly=True)
    res_id = fields.Integer(string="Document ID", readonly=True)
    document_name = fields.Char(compute="_compute_document_name", string="Document")
    tokens_in = fields.Integer(string="Input Tokens", readonly=True)
    tokens_out = fields.Integer(string="Output Tokens", readonly=True)
    duration_ms = fields.Integer(string="Duration (ms)", readonly=True)
    state = fields.Selection([("done", "Success"), ("error", "Error")], readonly=True)
    error_message = fields.Text(readonly=True)

    @api.depends("res_model", "res_id")
    def _compute_document_name(self):
        for log in self:
            name = False
            if log.res_model in self.env and log.res_id:
                record = self.env[log.res_model].browse(log.res_id).exists()
                name = record.display_name if record else False
            log.document_name = name

    @api.autovacuum
    def _gc_old_logs(self):
        """Keep the log small: delete entries older than 180 days."""
        limit = fields.Datetime.subtract(fields.Datetime.now(), days=180)
        self.sudo().search([("create_date", "<", limit)]).unlink()
