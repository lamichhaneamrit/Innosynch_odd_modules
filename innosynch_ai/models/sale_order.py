# Copyright 2026 Innosynch
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
from odoo import _, models
from odoo.tools import plaintext2html

SUMMARY_PROMPT = """Summarize this sales order for a colleague in the sales team.
Write in {lang}. Use at most 5 short bullet points starting with "- ":
current status, what is still open (delivery, invoice, payment) and the next
recommended action. Plain text only, no headings, no Markdown bold.

{data}"""


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def _isy_ai_order_context(self):
        self.ensure_one()
        lines = "\n".join(
            f"- {line.product_id.display_name}: ordered {line.product_uom_qty}, "
            f"delivered {line.qty_delivered}, invoiced {line.qty_invoiced}, "
            f"unit price {line.price_unit} {self.currency_id.name}"
            for line in self.order_line.filtered(lambda l: not l.display_type)
        ) or "- none"
        invoices = ", ".join(
            f"{inv.name} ({inv.state}, payment: {inv.payment_state}, "
            f"open: {inv.amount_residual} {inv.currency_id.name})"
            for inv in self.invoice_ids
        ) or "none"
        deliveries = "not tracked"
        if "picking_ids" in self._fields:
            deliveries = ", ".join(
                f"{p.name} ({p.state}, scheduled {p.scheduled_date.date() if p.scheduled_date else '-'})"
                for p in self.picking_ids
            ) or "none"
        return (
            f"Order: {self.name}\n"
            f"Order date: {self.date_order.date() if self.date_order else '-'}\n"
            f"Customer: {self.partner_id.display_name}\n"
            f"Salesperson: {self.user_id.name or '-'}\n"
            f"Status: {dict(self._fields['state'].selection).get(self.state)}\n"
            f"Invoice status: {self.invoice_status}\n"
            f"Total: {self.amount_total} {self.currency_id.name}\n"
            f"Lines:\n{lines}\n"
            f"Invoices: {invoices}\n"
            f"Deliveries: {deliveries}"
        )

    def action_isy_ai_summary(self):
        service = self.env["innosynch.ai.service"]
        lang = service.lang_label(self.env.lang or "en_US")
        for order in self:
            text = service.generate(
                SUMMARY_PROMPT.format(lang=lang, data=order._isy_ai_order_context()),
                purpose="order_summary", record=order,
            )
            order.message_post(
                body=plaintext2html(text),
                subject=_("AI summary"),
                subtype_xmlid="mail.mt_note",
            )
        return True

    def action_isy_ai_email(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("AI E-mail Draft"),
            "res_model": "innosynch.ai.email.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_order_id": self.id},
        }
