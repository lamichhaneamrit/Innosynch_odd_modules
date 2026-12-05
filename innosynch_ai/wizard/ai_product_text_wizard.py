# Copyright 2026 Innosynch
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import html_sanitize

TONES = [
    ("professional", "Professional"),
    ("friendly", "Friendly"),
    ("premium", "Premium / Luxury"),
    ("technical", "Technical / B2B"),
    ("playful", "Playful"),
]
LENGTHS = [
    ("short", "Short (2-3 sentences)"),
    ("medium", "Medium (1 paragraph + bullet points)"),
    ("long", "Long (several paragraphs, SEO)"),
]

PROMPT = """Write sales texts for the product below.

Language: {lang}
Tone: {tone}
Length of the shop description: {length}
SEO keywords to include naturally (if any): {keywords}
Extra instructions from the user: {instructions}

Product facts (do not claim anything beyond these facts):
{facts}

Answer with a JSON object with exactly these keys:
"sales_description": plain text, 1-3 sentences, used on quotations and invoices.
"shop_description_html": the online-shop description as simple HTML using only
<p>, <ul>, <li> and <strong> tags."""


def lang_selection(model):
    return model.env["res.lang"].get_installed()


class InnosynchAiProductTextWizard(models.TransientModel):
    _name = "innosynch.ai.product.text.wizard"
    _description = "Innosynch AI: generate product texts"

    product_tmpl_ids = fields.Many2many("product.template", string="Products", required=True)
    product_count = fields.Integer(compute="_compute_product_count")
    lang = fields.Selection(lang_selection, string="Language", required=True,
                            default=lambda self: self.env.lang or "en_US")
    tone = fields.Selection(TONES, required=True, default="professional")
    length = fields.Selection(LENGTHS, required=True, default="medium")
    keywords = fields.Char(string="SEO Keywords", help="Comma separated, optional")
    instructions = fields.Text(string="Extra Instructions",
                               help="Optional, e.g. 'mention free shipping in Germany'")
    has_ecommerce = fields.Boolean(compute="_compute_has_ecommerce")
    write_sale = fields.Boolean(string="Sales Description", default=True,
                                help="Text printed on quotations, orders and invoices")
    write_ecommerce = fields.Boolean(string="Website Shop Description", default=True)
    state = fields.Selection([("draft", "Draft"), ("preview", "Preview")], default="draft")
    result_sale = fields.Text(string="Sales Description (preview)")
    result_ecommerce = fields.Html(string="Shop Description (preview)", sanitize=True)

    @api.depends("product_tmpl_ids")
    def _compute_product_count(self):
        for wizard in self:
            wizard.product_count = len(wizard.product_tmpl_ids)

    def _compute_has_ecommerce(self):
        has = "description_ecommerce" in self.env["product.template"]._fields
        for wizard in self:
            wizard.has_ecommerce = has

    def _generate_for(self, product):
        service = self.env["innosynch.ai.service"]
        prompt = PROMPT.format(
            lang=service.lang_label(self.lang),
            tone=dict(TONES)[self.tone],
            length=dict(LENGTHS)[self.length],
            keywords=self.keywords or "-",
            instructions=self.instructions or "-",
            facts=product._isy_ai_product_facts(),
        )
        data = service.generate_json(prompt, purpose="product_text", record=product)
        return (
            str(data.get("sales_description") or "").strip(),
            html_sanitize(str(data.get("shop_description_html") or "")),
        )

    def _write_texts(self, product, sale_text, shop_html):
        vals = {}
        if self.write_sale and sale_text:
            vals["description_sale"] = sale_text
        if self.write_ecommerce and self.has_ecommerce and shop_html:
            vals["description_ecommerce"] = shop_html
        if vals:
            # Written in the chosen language, other translations stay untouched.
            product.with_context(lang=self.lang).write(vals)

    def _check_targets(self):
        if not self.write_sale and not (self.write_ecommerce and self.has_ecommerce):
            raise UserError(_("Select at least one text to write."))

    def _reopen(self):
        return {
            "type": "ir.actions.act_window",
            "res_model": self._name,
            "res_id": self.id,
            "view_mode": "form",
            "target": "new",
            "name": _("AI Product Text"),
        }

    def action_generate(self):
        """Single product: generate a preview the user can edit before applying."""
        self.ensure_one()
        self._check_targets()
        sale_text, shop_html = self._generate_for(self.product_tmpl_ids[:1])
        self.write({"result_sale": sale_text, "result_ecommerce": shop_html, "state": "preview"})
        return self._reopen()

    def action_apply(self):
        self.ensure_one()
        self._write_texts(self.product_tmpl_ids[:1], self.result_sale, self.result_ecommerce)
        return {"type": "ir.actions.act_window_close"}

    def action_generate_apply_all(self):
        """Several products: generate and write directly."""
        self.ensure_one()
        self._check_targets()
        for product in self.product_tmpl_ids:
            sale_text, shop_html = self._generate_for(product)
            self._write_texts(product, sale_text, shop_html)
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "type": "success",
                "message": _("AI texts written for %s products.", len(self.product_tmpl_ids)),
                "next": {"type": "ir.actions.act_window_close"},
            },
        }
