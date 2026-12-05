# Copyright 2026 Innosynch
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
from odoo import _, api, fields, models
from odoo.tools import plaintext2html

from .ai_product_text_wizard import lang_selection

INTENTS = [
    ("status", "Order status update"),
    ("followup", "Follow up on a quotation"),
    ("thanks", "Thank you for the order"),
    ("delay", "Apologize for a delivery delay"),
    ("payment", "Friendly payment reminder"),
    ("custom", "Custom (describe below)"),
]

PROMPT = """Write an e-mail from {sender} ({company}) to the customer {customer}
about the sales order below.

Purpose of the e-mail: {intent}
Extra instructions: {instructions}
Language: {lang}. Use the polite form of address that is usual in business e-mails
in this language.

Only state facts that are in the order data. Do not invent dates, discounts or
promises. Sign with the sender's name.

Order data:
{data}

Answer with a JSON object with the keys "subject" (one line) and "body" (plain text
with line breaks, no Markdown)."""


class InnosynchAiEmailWizard(models.TransientModel):
    _name = "innosynch.ai.email.wizard"
    _description = "Innosynch AI: draft customer e-mail"

    order_id = fields.Many2one("sale.order", required=True, readonly=True)
    partner_id = fields.Many2one(related="order_id.partner_id", string="Customer")
    intent = fields.Selection(INTENTS, string="Purpose", required=True, default="status")
    instructions = fields.Text(string="Extra Instructions")
    lang = fields.Selection(lang_selection, string="Language", required=True)

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        order = self.env["sale.order"].browse(res.get("order_id") or self.env.context.get("default_order_id"))
        installed = dict(self.env["res.lang"].get_installed())
        partner_lang = order.partner_id.lang
        res.setdefault("lang", partner_lang if partner_lang in installed else (self.env.lang or "en_US"))
        return res

    def action_draft(self):
        self.ensure_one()
        order = self.order_id
        service = self.env["innosynch.ai.service"]
        data = service.generate_json(
            PROMPT.format(
                sender=self.env.user.name,
                company=order.company_id.name,
                customer=order.partner_id.display_name,
                intent=dict(INTENTS)[self.intent],
                instructions=self.instructions or "-",
                lang=service.lang_label(self.lang),
                data=order._isy_ai_order_context(),
            ),
            purpose="order_email", record=order,
        )
        return {
            "type": "ir.actions.act_window",
            "name": _("Send E-mail"),
            "res_model": "mail.compose.message",
            "view_mode": "form",
            "views": [(False, "form")],
            "target": "new",
            "context": {
                "default_model": "sale.order",
                "default_res_ids": order.ids,
                "default_composition_mode": "comment",
                "default_partner_ids": order.partner_id.ids,
                "default_subject": str(data.get("subject") or order.name),
                "default_body": plaintext2html(str(data.get("body") or "")),
                "default_email_layout_xmlid": "mail.mail_notification_layout_with_responsible_signature",
            },
        }
