# Copyright 2026 Innosynch
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
import json
import re

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from .ai_product_text_wizard import lang_selection

TAG_RE = re.compile(r"<[^>]+>")


def _same_tags(source, translation):
    """A translated HTML term must keep exactly the tags of its source term,
    so the AI can never add links, scripts or other markup."""
    return TAG_RE.findall(source) == TAG_RE.findall(translation)


PROMPT = """Translate the product texts below from {source} into these languages:
{targets}

Rules:
- Translate like a professional e-commerce localizer: natural, idiomatic, correct grammar.
- Keep brand names, model numbers, units and numbers unchanged.
- Some values are lists of text fragments. Return a list with exactly the same
  number of fragments in the same order.
- Keep every HTML tag exactly as it is; translate only the text between tags.
- Do not add or remove information.

Source texts (JSON):
{source_json}

Answer with one JSON object. Its keys are the language codes ({codes}),
each value is an object with the same keys and value types as the source texts."""


class InnosynchAiTranslateWizard(models.TransientModel):
    _name = "innosynch.ai.translate.wizard"
    _description = "Innosynch AI: translate products"

    product_tmpl_ids = fields.Many2many("product.template", string="Products", required=True)
    product_count = fields.Integer(compute="_compute_product_count")
    source_lang = fields.Selection(lang_selection, string="Translate From", required=True,
                                   default=lambda self: self.env.lang or "en_US")
    target_lang_ids = fields.Many2many(
        "res.lang", string="Translate Into",
        domain="[('active', '=', True), ('code', '!=', source_lang)]",
        default=lambda self: self.env["res.lang"].search(
            [("active", "=", True), ("code", "!=", self.env.lang or "en_US")]),
    )
    active_lang_count = fields.Integer(
        compute="_compute_active_lang_count")
    has_ecommerce = fields.Boolean(compute="_compute_has_ecommerce")
    translate_name = fields.Boolean(string="Product Name", default=True)
    translate_sale = fields.Boolean(string="Sales Description", default=True)
    translate_ecommerce = fields.Boolean(string="Website Shop Description", default=True)

    @api.depends("product_tmpl_ids")
    def _compute_product_count(self):
        for wizard in self:
            wizard.product_count = len(wizard.product_tmpl_ids)

    def _compute_active_lang_count(self):
        count = self.env["res.lang"].search_count([("active", "=", True)])
        for wizard in self:
            wizard.active_lang_count = count

    def _compute_has_ecommerce(self):
        has = "description_ecommerce" in self.env["product.template"]._fields
        for wizard in self:
            wizard.has_ecommerce = has

    @api.onchange("source_lang")
    def _onchange_source_lang(self):
        self.target_lang_ids = self.target_lang_ids.filtered(lambda l: l.code != self.source_lang)

    def _fields_to_translate(self):
        names = []
        if self.translate_name:
            names.append("name")
        if self.translate_sale:
            names.append("description_sale")
        if self.translate_ecommerce and self.has_ecommerce:
            names.append("description_ecommerce")
        return names

    def _source_texts(self, product, field_names):
        """Texts to translate. Plain translated fields give one string; HTML fields
        translated term by term (like the shop description) give a list of terms."""
        record = product.with_context(lang=self.source_lang)
        texts = {}
        for name in field_names:
            field = product._fields[name]
            value = record[name]
            if not value:
                continue
            if callable(field.translate):
                terms = field.get_trans_terms(value)
                if terms:
                    texts[name] = terms
            else:
                texts[name] = str(value)
        return texts

    def _apply_translations(self, product, code, source, translated):
        """Write one language only. update_field_translations never touches the
        other languages (writing with a lang context would also overwrite the
        English fallback when English is not active)."""
        for name, src in source.items():
            new = translated.get(name)
            if isinstance(src, str):
                if isinstance(new, str) and new.strip():
                    product.update_field_translations(name, {code: new.strip()})
                continue
            if not isinstance(new, list) or len(new) != len(src):
                continue
            mapping = {
                old: str(term).strip() for old, term in zip(src, new)
                if isinstance(term, str) and term.strip() and _same_tags(old, term)
            }
            if mapping:
                product.update_field_translations(name, {code: mapping}, source_lang=self.source_lang)

    def action_open_languages(self):
        return self.env["ir.actions.act_window"]._for_xml_id("base.res_lang_act_window")

    def action_translate(self):
        self.ensure_one()
        field_names = self._fields_to_translate()
        targets = self.target_lang_ids.filtered(lambda l: l.code != self.source_lang)
        if not field_names:
            raise UserError(_("Select at least one text to translate."))
        if not targets:
            raise UserError(_("Select at least one target language. Activate more languages "
                              "in Settings > Languages first."))
        service = self.env["innosynch.ai.service"]
        codes = targets.mapped("code")
        done = 0
        for product in self.product_tmpl_ids:
            source = self._source_texts(product, field_names)
            if not source:
                continue
            prompt = PROMPT.format(
                source=service.lang_label(self.source_lang),
                targets="\n".join(f"- {service.lang_label(c)}" for c in codes),
                codes=", ".join(codes),
                source_json=json.dumps(source, ensure_ascii=False, indent=1),
            )
            result = service.generate_json(prompt, purpose="translate", record=product)
            for code in codes:
                self._apply_translations(product, code, source, result.get(code) or {})
            done += 1
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "type": "success",
                "message": _("%(count)s products translated into %(langs)s.",
                             count=done, langs=", ".join(targets.mapped("name"))),
                "next": {"type": "ir.actions.act_window_close"},
            },
        }
