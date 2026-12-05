# Copyright 2026 Innosynch
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
from odoo import fields, models

CONNECTION_DOMAIN = "[('active', '=', True)]"


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    isy_ai_default_connection_id = fields.Many2one(
        "innosynch.ai.connection", string="Default AI", domain=CONNECTION_DOMAIN,
        config_parameter="innosynch_ai.default_connection_id",
        help="Used by every AI feature that has no connection of its own below.",
    )
    isy_ai_connection_product_text_id = fields.Many2one(
        "innosynch.ai.connection", string="Product Texts", domain=CONNECTION_DOMAIN,
        config_parameter="innosynch_ai.connection_product_text_id",
    )
    isy_ai_connection_translate_id = fields.Many2one(
        "innosynch.ai.connection", string="Translations", domain=CONNECTION_DOMAIN,
        config_parameter="innosynch_ai.connection_translate_id",
    )
    isy_ai_connection_order_summary_id = fields.Many2one(
        "innosynch.ai.connection", string="Order Summaries", domain=CONNECTION_DOMAIN,
        config_parameter="innosynch_ai.connection_order_summary_id",
    )
    isy_ai_connection_order_email_id = fields.Many2one(
        "innosynch.ai.connection", string="Customer E-mails", domain=CONNECTION_DOMAIN,
        config_parameter="innosynch_ai.connection_order_email_id",
    )
    isy_ai_connection_count = fields.Integer(compute="_compute_isy_ai_connection_count")
    isy_ai_brand_voice = fields.Char(
        string="Brand Voice", config_parameter="innosynch_ai.brand_voice",
        help="Optional style rules added to every request, e.g. "
             "'Friendly, short sentences, use the informal Du in German, no emojis'.",
    )

    def _compute_isy_ai_connection_count(self):
        count = self.env["innosynch.ai.connection"].search_count([])
        for settings in self:
            settings.isy_ai_connection_count = count
