# Copyright 2026 Innosynch
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
from odoo import _, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    def _isy_ai_open_wizard(self, res_model, name):
        return {
            "type": "ir.actions.act_window",
            "name": name,
            "res_model": res_model,
            "view_mode": "form",
            "target": "new",
            "context": {"default_product_tmpl_ids": self.ids},
        }

    def action_isy_ai_product_text(self):
        return self._isy_ai_open_wizard("innosynch.ai.product.text.wizard", _("AI Product Text"))

    def action_isy_ai_translate(self):
        return self._isy_ai_open_wizard("innosynch.ai.translate.wizard", _("AI Translate"))

    def _isy_ai_product_facts(self):
        """Facts about the product the AI may use. Nothing else may be claimed."""
        self.ensure_one()
        facts = [
            f"Product name: {self.name}",
            f"Category: {self.categ_id.display_name or '-'}",
            f"Sales price: {self.list_price} {self.currency_id.name}",
        ]
        if self.default_code:
            facts.append(f"Internal reference: {self.default_code}")
        if self.attribute_line_ids:
            facts.append("Variants: " + "; ".join(
                f"{line.attribute_id.name}: {', '.join(line.value_ids.mapped('name'))}"
                for line in self.attribute_line_ids
            ))
        if self.description_sale:
            facts.append(f"Current sales description: {self.description_sale}")
        if self.description:
            facts.append(f"Internal notes: {self.description}")
        return "\n".join(facts)
