# Copyright 2026 Innosynch
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
import base64
import csv
import hmac
import io
import logging
import secrets
from datetime import timedelta

from lxml import etree

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import html2plaintext
from odoo.tools.safe_eval import safe_eval

_logger = logging.getLogger(__name__)

G_NS = "http://base.google.com/ns/1.0"
MAX_TITLE = 150
MAX_DESCRIPTION = 5000
MAX_ISSUES_SHOWN = 300

# Columns of each channel, in output order. Values that are lists become
# repeated XML elements, or comma separated values in CSV.
CHANNEL_KEYS = {
    "google": [
        "id", "item_group_id", "title", "description", "link", "image_link",
        "additional_image_link", "availability", "price", "sale_price", "brand", "gtin",
        "mpn", "identifier_exists", "condition", "google_product_category", "product_type",
        "shipping_weight", "custom_label_0",
    ],
    "meta": [
        "id", "item_group_id", "title", "description", "link", "image_link",
        "additional_image_link", "availability", "quantity_to_sell_on_facebook", "price",
        "sale_price", "brand", "gtin", "mpn", "condition", "google_product_category",
        "product_type", "shipping_weight", "custom_label_0",
    ],
    "other": [
        "id", "sku", "item_group_id", "title", "description", "link", "image_link",
        "additional_image_link", "availability", "quantity", "price", "sale_price", "currency",
        "brand", "gtin", "mpn", "condition", "category", "google_product_category", "weight",
        "tags",
    ],
}

AVAILABILITY = {
    "google": {True: "in_stock", False: "out_of_stock"},
    "meta": {True: "in stock", False: "out of stock"},
    "other": {True: "in_stock", False: "out_of_stock"},
}

# Changing one of these makes the cached file outdated.
CONFIG_FIELDS = {
    "channel", "file_format", "website_id", "pricelist_id", "lang_id", "product_domain",
    "include_out_of_stock", "warehouse_id", "price_tax_included", "show_sale_price",
    "default_brand", "max_additional_images",
}


def _new_token():
    return secrets.token_urlsafe(24)


class InnosynchProductFeed(models.Model):
    _name = "innosynch.product.feed"
    _description = "Innosynch Product Feed"
    _order = "sequence, id"

    name = fields.Char(required=True)
    active = fields.Boolean(default=True)
    sequence = fields.Integer(default=10)
    channel = fields.Selection(
        [
            ("google", "Google Merchant Center"),
            ("meta", "Meta (Facebook & Instagram)"),
            ("other", "Other (price comparison, marketplace, ...)"),
        ],
        required=True, default="google",
        help="Decides the column names and values, following the specification of the channel.")
    file_format = fields.Selection(
        [("xml", "XML"), ("csv", "CSV")], string="File Format", required=True, default="xml")

    # -- which products --------------------------------------------------
    website_id = fields.Many2one(
        "website", required=True, ondelete="cascade",
        default=lambda self: self.env["website"].get_current_website(),
        help="Products published on this website are listed, with links to this website.")
    company_id = fields.Many2one(related="website_id.company_id", store=True)
    product_domain = fields.Char(
        string="Product Filter", default="[]",
        help="Only products matching this filter are listed. Products must also be "
             "published, can be sold, and must not be excluded from feeds.")
    include_out_of_stock = fields.Boolean(
        string="List Out-of-Stock Products", default=True,
        help="List them as 'out of stock'. Ads platforms then stop ads for them, "
             "but keep their history. Uncheck to leave them out of the feed.")
    warehouse_id = fields.Many2one(
        "stock.warehouse", string="Stock From Warehouse",
        domain="[('company_id', '=', company_id)]",
        help="Stock is counted in this warehouse only. Empty: all warehouses.")

    # -- prices and texts -----------------------------------------------
    pricelist_id = fields.Many2one(
        "product.pricelist", string="Pricelist", required=True,
        domain="[('company_id', 'in', (False, company_id))]",
        default=lambda self: self._default_pricelist())
    currency_id = fields.Many2one(related="pricelist_id.currency_id")
    price_tax_included = fields.Boolean(
        string="Prices Including Taxes", default=True,
        help="Required in the EU and most other countries: show prices with VAT. "
             "Uncheck only for the US, Canada, or business-to-business feeds.")
    show_sale_price = fields.Boolean(
        string="Show Discounts as Sale Price", default=True,
        help="When the pricelist gives a lower price than the sales price, send the "
             "sales price as 'price' and the lower one as 'sale_price'. Shops and ads "
             "then show the old price crossed out.")
    website_lang_ids = fields.Many2many(related="website_id.language_ids")
    lang_id = fields.Many2one(
        "res.lang", string="Language", required=True,
        domain="[('id', 'in', website_lang_ids)]",
        default=lambda self: self.env["website"].get_current_website().default_lang_id,
        help="Language of titles, descriptions and links.")
    default_brand = fields.Char(
        string="Default Brand",
        default=lambda self: self.env.company.name,
        help="Used for products without their own brand.")
    max_additional_images = fields.Integer(
        string="Extra Images per Product", default=10,
        help="Google and Meta accept up to 10 extra images (from the product's extra media).")

    # -- refresh and access -----------------------------------------------
    auto_refresh = fields.Boolean(string="Refresh Automatically", default=True)
    refresh_interval = fields.Integer(
        string="Refresh Every (Hours)", default=6,
        help="The feed file is rebuilt in the background at this interval. "
             "Ads platforms usually fetch the feed once a day.")
    access_token = fields.Char(
        string="Access Token", required=True, copy=False, readonly=True,
        default=lambda self: _new_token(), groups="sales_team.group_sale_manager,website.group_website_designer")
    feed_url = fields.Char(string="Feed URL", compute="_compute_feed_url")
    feed_data = fields.Binary(string="Feed File", attachment=True, readonly=True, copy=False)
    feed_filename = fields.Char(compute="_compute_feed_filename")
    last_generated = fields.Datetime(readonly=True, copy=False)
    product_count = fields.Integer(string="Products in Feed", readonly=True, copy=False)
    issue_count = fields.Integer(string="Issues", readonly=True, copy=False)
    issues = fields.Text(readonly=True, copy=False)

    @api.model
    def _default_pricelist(self):
        website = self.env["website"].get_current_website()
        return website.pricelist_ids[:1] or self.env["product.pricelist"].search(
            [("company_id", "in", (False, self.env.company.id))], limit=1)

    @api.depends("file_format")
    def _compute_feed_filename(self):
        for feed in self:
            feed.feed_filename = f"products.{feed.file_format or 'xml'}"

    @api.depends("access_token", "file_format", "website_id")
    def _compute_feed_url(self):
        for feed in self:
            if not feed.id or not feed.website_id:
                feed.feed_url = False
                continue
            token = feed.sudo().access_token
            feed.feed_url = (f"{feed.website_id.get_base_url()}/innosynch/feed/"
                             f"{feed.id}/{token}/{feed.feed_filename}")

    @api.constrains("product_domain")
    def _check_product_domain(self):
        for feed in self:
            try:
                self.env["product.product"]._search(feed._get_domain())
            except Exception as error:
                raise ValidationError(_("The product filter is not valid: %s", error)) from error

    @api.constrains("refresh_interval", "max_additional_images")
    def _check_numbers(self):
        for feed in self:
            if feed.refresh_interval < 1:
                raise ValidationError(_("Refresh at most every hour (1 or more)."))
            if not 0 <= feed.max_additional_images <= 10:
                raise ValidationError(_("Extra images per product must be between 0 and 10."))

    @api.onchange("website_id")
    def _onchange_website_id(self):
        if self.website_id:
            self.lang_id = self.website_id.default_lang_id
            if self.website_id.pricelist_ids:
                self.pricelist_id = self.website_id.pricelist_ids[:1]

    def write(self, vals):
        if CONFIG_FIELDS & set(vals) and "feed_data" not in vals:
            vals = dict(vals, feed_data=False)  # rebuilt on the next request
        return super().write(vals)

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def action_generate(self):
        for feed in self:
            feed._generate()
        if len(self) == 1:
            message = _("%(count)s products in the feed, %(issues)s issues.",
                        count=self.product_count, issues=self.issue_count)
        else:
            message = _("%s feeds refreshed.", len(self))
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "type": "warning" if any(self.mapped("issue_count")) else "success",
                "message": message,
                "next": {"type": "ir.actions.client", "tag": "soft_reload"},
            },
        }

    def action_open_feed(self):
        self.ensure_one()
        return {"type": "ir.actions.act_url", "url": self.feed_url, "target": "new"}

    def action_view_products(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Products in %s", self.name),
            "res_model": "product.product",
            "view_mode": "list,form",
            "domain": self._get_domain(),
            "context": {"create": False},
        }

    def action_new_token(self):
        """Invalidate the old URL, e.g. when it leaked."""
        for feed in self:
            feed.sudo().access_token = _new_token()

    @api.model
    def _cron_refresh_feeds(self):
        now = fields.Datetime.now()
        for feed in self.search([("auto_refresh", "=", True)]):
            due = not feed.last_generated or (
                feed.last_generated + timedelta(hours=feed.refresh_interval) <= now)
            if not due:
                continue
            try:
                with self.env.cr.savepoint():
                    feed._generate()
            except Exception:
                _logger.exception("Innosynch product feed %s could not be generated", feed.id)

    # ------------------------------------------------------------------
    # Access from the controller
    # ------------------------------------------------------------------
    @api.model
    def _get_feed_by_token(self, feed_id, token):
        """The feed if the token is right, else an empty recordset (always sudo)."""
        feed = self.sudo().browse(feed_id).exists()
        if not feed or not feed.active or not token:
            return self.sudo().browse()
        if not hmac.compare_digest(feed.access_token.encode(), str(token).encode()):
            return self.sudo().browse()
        return feed

    def _get_content(self):
        """The feed file, built now if there is no up-to-date file."""
        self.ensure_one()
        if not self.feed_data:
            self._generate()
        return base64.b64decode(self.feed_data or b"")

    # ------------------------------------------------------------------
    # Building the feed
    # ------------------------------------------------------------------
    def _get_domain(self):
        self.ensure_one()
        extra = safe_eval(self.product_domain or "[]")
        if not isinstance(extra, list):
            raise ValueError(_("the filter must be a list"))
        return [
            ("sale_ok", "=", True),
            ("is_published", "=", True),
            ("isy_feed_exclude", "=", False),
            ("website_id", "in", (False, self.website_id.id)),
            ("company_id", "in", (False, self.website_id.company_id.id)),
        ] + extra

    def _feed_env(self):
        """The feed with the language, website and company it is built for."""
        company = self.website_id.company_id
        ctx = {
            "lang": self.lang_id.code,
            "website_id": self.website_id.id,
            "display_default_code": False,
        }
        if self.warehouse_id:
            ctx["warehouse_id"] = self.warehouse_id.id
        return self.with_company(company).with_context(**ctx)

    def _generate(self):
        self.ensure_one()
        feed = self._feed_env()
        products = feed.env["product.product"].search(feed._get_domain(), order="product_tmpl_id, id")
        items, issues = [], []
        for product in products:
            values, problems = feed._isy_feed_item_values(product)
            label = f"[{product.id}] {product.display_name}"
            issues.extend(f"{label}: {problem}" for problem in problems)
            if values:
                items.append(values)
        if feed.file_format == "csv":
            content = feed._render_csv(items)
        else:
            content = feed._render_xml(items)
        self.sudo().write({
            "feed_data": base64.b64encode(content),
            "last_generated": fields.Datetime.now(),
            "product_count": len(items),
            "issue_count": len(issues),
            "issues": "\n".join(issues[:MAX_ISSUES_SHOWN]) + (
                _("\n... and %s more", len(issues) - MAX_ISSUES_SHOWN)
                if len(issues) > MAX_ISSUES_SHOWN else ""),
        })
        return content

    # -- one product ------------------------------------------------------
    def _isy_feed_item_values(self, product):
        """Values of one feed item, keyed by the channel's column names.

        Returns ``(values, problems)``. ``values`` is False when the product must be
        left out. Override this method to add or change columns.
        """
        problems = []
        template = product.product_tmpl_id
        price, sale_price = self._isy_prices(product)
        if price <= 0:
            return False, [_("left out: no price")]
        in_stock, quantity = self._isy_stock(product)
        if not in_stock and not self.include_out_of_stock:
            return False, []

        base_url = self.website_id.get_base_url()
        image_link = ""
        if product.image_1920:
            image_link = f"{base_url}/web/image/product.product/{product.id}/image_1920"
        else:
            problems.append(_("no image: Google and Meta reject items without an image"))
        extra_images = [
            f"{base_url}/web/image/product.image/{image.id}/image_1920"
            for image in (product.product_variant_image_ids | template.product_template_image_ids)
            if image.image_1920
        ][: self.max_additional_images]

        gtin = self._isy_gtin(product.barcode)
        if product.barcode and not gtin:
            problems.append(_("barcode %s is not a valid GTIN (EAN/UPC), not sent", product.barcode))
        mpn = product.default_code or ""
        brand = template.isy_feed_brand or self.default_brand or ""
        if self.channel == "google" and not gtin and not mpn:
            problems.append(_("no barcode (GTIN) and no internal reference: sent with identifier_exists=no"))

        category = template.public_categ_ids[:1]
        category_path = category.display_name.replace(" / ", " > ") if category else ""
        currency = self.pricelist_id.currency_id.name
        weight = ""
        if product.weight:
            weight = f"{product.weight:g} {product.weight_uom_name}"
        tags = ", ".join(template.product_tag_ids.mapped("name"))

        facts = {
            "id": str(product.id),
            "sku": product.default_code or "",
            "item_group_id": f"T{template.id}" if template.product_variant_count > 1 else "",
            "title": (product.display_name or "")[:MAX_TITLE],
            "description": self._isy_description(product),
            "link": self._isy_link(product, base_url),
            "image_link": image_link,
            "additional_image_link": extra_images,
            "in_stock": in_stock,
            "quantity": "" if quantity is None else str(int(max(quantity, 0))),
            "price": price,
            "sale_price": sale_price,
            "currency": currency,
            "brand": brand,
            "gtin": gtin,
            "mpn": mpn,
            "condition": template.isy_feed_condition or "new",
            "google_product_category": self._isy_google_category(template),
            "category": category_path,
            "weight": weight,
            "tags": tags,
        }
        return self._isy_channel_values(facts), problems

    def _isy_channel_values(self, facts):
        """Turn the neutral product facts into the columns of the feed's channel."""
        money = self.pricelist_id.currency_id
        if self.channel == "other":
            def fmt(amount):
                return f"{money.round(amount):.{money.decimal_places}f}"
        else:
            def fmt(amount):
                return f"{money.round(amount):.{money.decimal_places}f} {money.name}"
        values = dict(facts)
        values["availability"] = AVAILABILITY[self.channel][facts["in_stock"]]
        values["price"] = fmt(facts["price"])
        values["sale_price"] = fmt(facts["sale_price"]) if facts["sale_price"] else ""
        values["product_type"] = facts["category"]
        values["shipping_weight"] = facts["weight"]
        values["custom_label_0"] = facts["tags"][:100]
        values["quantity_to_sell_on_facebook"] = facts["quantity"]
        values["identifier_exists"] = "" if facts["gtin"] or facts["mpn"] else "no"
        return {key: values.get(key, "") for key in CHANNEL_KEYS[self.channel]}

    def _isy_prices(self, product):
        """``(price, sale_price)`` in the pricelist currency. ``sale_price`` is 0
        when there is no discount to show."""
        pricelist = self.pricelist_id
        currency = pricelist.currency_id
        company = self.env.company
        today = fields.Date.context_today(self)
        final = pricelist._get_product_price(product, 1.0, currency=currency)
        regular = product.currency_id._convert(product.lst_price, currency, company, today)
        taxes = product.taxes_id.filtered_domain(
            self.env["account.tax"]._check_company_domain(company))
        if taxes:
            final = self._isy_apply_taxes(taxes, final, currency, product)
            regular = self._isy_apply_taxes(taxes, regular, currency, product)
        if self.show_sale_price and currency.compare_amounts(final, regular) < 0:
            return regular, final
        return final, 0.0

    def _isy_apply_taxes(self, taxes, amount, currency, product):
        """Price with or without taxes, as the feed requires, whether the
        product's taxes are included in its price or not."""
        result = taxes.compute_all(amount, currency=currency, quantity=1.0, product=product)
        return result["total_included" if self.price_tax_included else "total_excluded"]

    def _isy_stock(self, product):
        """``(in_stock, quantity)``. ``quantity`` is None for products without stock
        tracking. A product without stock that the shop still sells
        ("Continue selling when out-of-stock") counts as in stock, like in the shop."""
        if not product.is_storable:
            return True, None
        quantity = product.free_qty
        if quantity > 0:
            return True, quantity
        if product.allow_out_of_stock_order:
            return True, None  # no stock limit: "0 left" would stop Meta from selling it
        return False, quantity

    def _isy_description(self, product):
        template = product.product_tmpl_id
        text = ""
        if template.description_ecommerce:
            text = html2plaintext(template.description_ecommerce)
        text = (text or template.description_sale or product.display_name or "").strip()
        return text[:MAX_DESCRIPTION]

    def _isy_link(self, product, base_url):
        lang = self.lang_id
        prefix = ""
        if lang != self.website_id.default_lang_id:
            prefix = f"/{lang.url_code}"
        # same URL as the shop's own links (its slug contains the internal reference)
        url = product.with_context(display_default_code=True).website_url
        return f"{base_url}{prefix}{url}"

    def _isy_google_category(self, template):
        if template.isy_google_category:
            return template.isy_google_category
        for category in template.public_categ_ids:
            while category:
                if category.isy_google_category:
                    return category.isy_google_category
                category = category.parent_id
        return ""

    @staticmethod
    def _isy_gtin(barcode):
        """The barcode if it is a valid GTIN-8/12/13/14 (check digit included), else ''."""
        code = (barcode or "").strip()
        if not code.isdigit() or len(code) not in (8, 12, 13, 14):
            return ""
        digits = [int(c) for c in code]
        total = sum(d * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(digits[:-1])))
        return code if (10 - total % 10) % 10 == digits[-1] else ""

    # -- files ----------------------------------------------------------
    def _render_xml(self, items):
        if self.channel == "other":
            root = etree.Element("products")
            for item in items:
                node = etree.SubElement(root, "product")
                for key, value in item.items():
                    for single in value if isinstance(value, list) else [value]:
                        if single != "":
                            etree.SubElement(node, key).text = single
            return etree.tostring(root, xml_declaration=True, encoding="UTF-8", pretty_print=True)

        rss = etree.Element("rss", version="2.0", nsmap={"g": G_NS})
        channel = etree.SubElement(rss, "channel")
        etree.SubElement(channel, "title").text = self.name
        etree.SubElement(channel, "link").text = self.website_id.get_base_url()
        etree.SubElement(channel, "description").text = _(
            "Products of %s, generated by Innosynch Product Feeds", self.website_id.name)
        for item in items:
            node = etree.SubElement(channel, "item")
            for key, value in item.items():
                for single in value if isinstance(value, list) else [value]:
                    if single != "":
                        etree.SubElement(node, f"{{{G_NS}}}{key}").text = single
        return etree.tostring(rss, xml_declaration=True, encoding="UTF-8", pretty_print=True)

    def _render_csv(self, items):
        output = io.StringIO()
        writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL, lineterminator="\n")
        keys = CHANNEL_KEYS[self.channel]
        writer.writerow(keys)
        for item in items:
            writer.writerow([
                ",".join(item[key]) if isinstance(item[key], list) else item[key]
                for key in keys
            ])
        return output.getvalue().encode("utf-8")

    def copy_data(self, default=None):
        vals_list = super().copy_data(default=default)
        return [dict(vals, name=_("%s (copy)", feed.name)) for feed, vals in zip(self, vals_list)]
