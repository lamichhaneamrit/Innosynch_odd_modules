# Copyright 2026 Innosynch
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
import base64
import csv
import io
from datetime import timedelta

from lxml import etree

from odoo import fields
from odoo.exceptions import ValidationError
from odoo.tests import HttpCase, TransactionCase, tagged

G = "{http://base.google.com/ns/1.0}"


class FeedCommon(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.website = cls.env["website"].search([("company_id", "=", cls.env.company.id)], limit=1)
        cls.company = cls.website.company_id
        cls.currency = cls.company.currency_id
        cls.pricelist = cls.env["product.pricelist"].create({
            "name": "Feed test pricelist", "currency_id": cls.currency.id,
            "company_id": cls.company.id,
        })
        cls.tax = cls.env["account.tax"].create({
            "name": "Test VAT 19%", "amount": 19, "amount_type": "percent",
            "type_tax_use": "sale", "company_id": cls.company.id,
        })
        cls.parent_categ = cls.env["product.public.category"].create({
            "name": "Furniture", "isy_google_category": "436",
        })
        cls.categ = cls.env["product.public.category"].create({
            "name": "Tables", "parent_id": cls.parent_categ.id,
        })
        cls.table = cls._product("ISYT-TABLE", "Oak Table", 100, barcode="4006381333931",
                                 public_categ_ids=[(6, 0, cls.categ.ids)],
                                 description_sale="Solid oak.",
                                 image_1920=cls._png())
        cls.feed = cls.env["innosynch.product.feed"].create({
            "name": "Google DE", "channel": "google", "file_format": "xml",
            "website_id": cls.website.id, "pricelist_id": cls.pricelist.id,
            "lang_id": cls.website.default_lang_id.id, "default_brand": "Innosynch Test",
            "product_domain": "[('default_code', '=like', 'ISYT-%')]",
        })

    @classmethod
    def _product(cls, code, name, price, **vals):
        return cls.env["product.product"].create(dict({
            "name": name, "default_code": code, "list_price": price, "sale_ok": True,
            "is_published": True, "website_id": False, "taxes_id": [(6, 0, cls.tax.ids)],
        }, **vals))

    @staticmethod
    def _png():
        return base64.b64encode(bytes.fromhex(
            "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
            "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082"))

    def _items(self, feed=None):
        feed = feed or self.feed
        content = feed._generate()
        root = etree.fromstring(content)
        items = {}
        for item in root.iter("item"):
            values = {}
            for child in item:
                key = child.tag.replace(G, "")
                values.setdefault(key, []).append(child.text)
            items[values["mpn"][0] if "mpn" in values else values["id"][0]] = {
                key: value[0] if len(value) == 1 else value for key, value in values.items()}
        return items


@tagged("post_install", "-at_install")
class TestProductFeeds(FeedCommon):

    def test_google_xml_item(self):
        item = self._items()["ISYT-TABLE"]
        self.assertEqual(item["id"], str(self.table.id))
        self.assertEqual(item["title"], "Oak Table")
        self.assertEqual(item["description"], "Solid oak.")
        self.assertEqual(item["price"], f"119.00 {self.currency.name}")
        self.assertEqual(item["availability"], "in_stock")
        self.assertEqual(item["brand"], "Innosynch Test")
        self.assertEqual(item["gtin"], "4006381333931")
        self.assertEqual(item["condition"], "new")
        self.assertEqual(item["product_type"], "Furniture > Tables")
        self.assertEqual(item["google_product_category"], "436", "inherited from the parent category")
        base_url = self.website.get_base_url()
        self.assertEqual(item["link"], base_url + self.table.website_url)
        self.assertIn("isyt-table-oak-table", item["link"])
        self.assertEqual(item["image_link"],
                         f"{base_url}/web/image/product.product/{self.table.id}/image_1920")
        self.assertNotIn("sale_price", item)
        self.assertNotIn("identifier_exists", item)
        self.assertEqual(self.feed.product_count, 1)

    def test_only_published_sellable_not_excluded(self):
        self._product("ISYT-HIDDEN", "Hidden", 10, is_published=False)
        self._product("ISYT-NOSALE", "Not for sale", 10, sale_ok=False)
        excluded = self._product("ISYT-EXCL", "Excluded", 10)
        excluded.product_tmpl_id.isy_feed_exclude = True
        self.assertEqual(set(self._items()), {"ISYT-TABLE"})

    def test_product_filter(self):
        chair = self._product("ISYT-CHAIR", "Chair", 50)
        self.assertIn("ISYT-CHAIR", self._items())
        self.feed.product_domain = f"[('id', '=', {chair.id})]"
        self.assertEqual(set(self._items()), {"ISYT-CHAIR"})
        with self.assertRaises(ValidationError):
            self.feed.product_domain = "[('no_such_field', '=', 1)]"

    def test_zero_price_left_out_with_issue(self):
        self._product("ISYT-FREE", "Free sample", 0)
        self.assertNotIn("ISYT-FREE", self._items())
        self.assertIn("no price", self.feed.issues)

    def test_variants_share_item_group(self):
        color = self.env["product.attribute"].create({
            "name": "Feed Color",
            "value_ids": [(0, 0, {"name": "Red"}), (0, 0, {"name": "Blue"})],
        })
        template = self.env["product.template"].create({
            "name": "Lamp", "list_price": 20, "is_published": True,
            "taxes_id": [(6, 0, self.tax.ids)],
            "attribute_line_ids": [(0, 0, {
                "attribute_id": color.id, "value_ids": [(6, 0, color.value_ids.ids)]})],
        })
        for index, variant in enumerate(template.product_variant_ids):
            variant.default_code = f"ISYT-LAMP-{index}"
        items = self._items()
        lamps = [items["ISYT-LAMP-0"], items["ISYT-LAMP-1"]]
        self.assertEqual({lamp["item_group_id"] for lamp in lamps}, {f"T{template.id}"})
        self.assertEqual({lamp["title"] for lamp in lamps}, {"Lamp (Red)", "Lamp (Blue)"})
        self.assertNotEqual(lamps[0]["link"], lamps[1]["link"])
        self.assertNotIn("item_group_id", items["ISYT-TABLE"])

    def test_discount_as_sale_price(self):
        self.pricelist.item_ids = [(0, 0, {
            "applied_on": "3_global", "compute_price": "percentage", "percent_price": 10})]
        item = self._items()["ISYT-TABLE"]
        self.assertEqual(item["price"], f"119.00 {self.currency.name}")
        self.assertEqual(item["sale_price"], f"107.10 {self.currency.name}")
        self.feed.show_sale_price = False
        item = self._items()["ISYT-TABLE"]
        self.assertEqual(item["price"], f"107.10 {self.currency.name}")
        self.assertNotIn("sale_price", item)

    def test_prices_without_tax(self):
        self.feed.price_tax_included = False
        self.assertEqual(self._items()["ISYT-TABLE"]["price"], f"100.00 {self.currency.name}")

    def test_tax_included_in_product_price(self):
        self.tax.price_include_override = "tax_included"
        self.assertEqual(self._items()["ISYT-TABLE"]["price"], f"100.00 {self.currency.name}")
        self.feed.price_tax_included = False
        self.assertEqual(self._items()["ISYT-TABLE"]["price"], f"84.03 {self.currency.name}")

    def test_stock(self):
        storable = self._product("ISYT-STOCK", "Shelf", 30, is_storable=True,
                                 allow_out_of_stock_order=False)
        self.assertEqual(self._items()["ISYT-STOCK"]["availability"], "out_of_stock")
        storable.allow_out_of_stock_order = True
        item = self._items()["ISYT-STOCK"]
        self.assertEqual(item["availability"], "in_stock", "the shop still sells it")
        self.assertEqual(self.feed._isy_stock(storable), (True, None), "no quantity limit")
        storable.allow_out_of_stock_order = False
        self.feed.include_out_of_stock = False
        self.assertNotIn("ISYT-STOCK", self._items())
        warehouse = self.env["stock.warehouse"].search([("company_id", "=", self.company.id)], limit=1)
        self.env["stock.quant"]._update_available_quantity(storable, warehouse.lot_stock_id, 7)
        self.env.invalidate_all()  # stock is computed; a new request would not have it cached
        self.assertEqual(self._items()["ISYT-STOCK"]["availability"], "in_stock")

    def test_meta_csv(self):
        storable = self._product("ISYT-STOCK", "Shelf", 30, is_storable=True)
        warehouse = self.env["stock.warehouse"].search([("company_id", "=", self.company.id)], limit=1)
        self.env["stock.quant"]._update_available_quantity(storable, warehouse.lot_stock_id, 7)
        self.feed.write({"channel": "meta", "file_format": "csv"})
        rows = list(csv.DictReader(io.StringIO(self.feed._generate().decode())))
        by_code = {row["mpn"]: row for row in rows}
        self.assertEqual(by_code["ISYT-STOCK"]["availability"], "in stock")
        self.assertEqual(by_code["ISYT-STOCK"]["quantity_to_sell_on_facebook"], "7")
        self.assertEqual(by_code["ISYT-TABLE"]["quantity_to_sell_on_facebook"], "")
        self.assertEqual(by_code["ISYT-TABLE"]["price"], f"119.00 {self.currency.name}")
        self.assertNotIn("identifier_exists", rows[0])

    def test_other_xml(self):
        self.feed.channel = "other"
        root = etree.fromstring(self.feed._generate())
        self.assertEqual(root.tag, "products")
        product = root.find("product")
        self.assertEqual(product.findtext("sku"), "ISYT-TABLE")
        self.assertEqual(product.findtext("price"), "119.00")
        self.assertEqual(product.findtext("currency"), self.currency.name)

    def test_identifiers_and_issues(self):
        self.assertEqual(self.feed._isy_gtin("4006381333931"), "4006381333931")
        self.assertEqual(self.feed._isy_gtin("4006381333932"), "", "wrong check digit")
        self.assertEqual(self.feed._isy_gtin("ABC"), "")
        self._product("ISYT-BADEAN", "Bad barcode", 10, barcode="1234567890123")
        bare = self._product(False, "No identifiers", 10)
        self.feed.product_domain = (
            f"['|', ('default_code', '=like', 'ISYT-%'), ('id', '=', {bare.id})]")
        items = self._items()
        self.assertNotIn("gtin", items["ISYT-BADEAN"])
        self.assertEqual(items[str(bare.id)]["identifier_exists"], "no")
        self.assertIn("not a valid GTIN", self.feed.issues)
        self.assertIn("no image", self.feed.issues)

    def test_extra_images_and_brand(self):
        self.table.product_tmpl_id.isy_feed_brand = "Own Brand"
        self.env["product.image"].create([
            {"name": f"img {i}", "image_1920": self._png(),
             "product_tmpl_id": self.table.product_tmpl_id.id} for i in range(3)])
        self.feed.max_additional_images = 2
        item = self._items()["ISYT-TABLE"]
        self.assertEqual(len(item["additional_image_link"]), 2)
        self.assertEqual(item["brand"], "Own Brand")

    def test_settings_change_clears_cached_file(self):
        self.feed._generate()
        self.assertTrue(self.feed.feed_data)
        self.feed.name = "Renamed"
        self.assertTrue(self.feed.feed_data, "the name does not change the content")
        self.feed.price_tax_included = False
        self.assertFalse(self.feed.feed_data)

    def test_token_check(self):
        Feed = self.env["innosynch.product.feed"]
        token = self.feed.access_token
        self.assertEqual(Feed._get_feed_by_token(self.feed.id, token), self.feed)
        self.assertFalse(Feed._get_feed_by_token(self.feed.id, "wrong"))
        self.assertFalse(Feed._get_feed_by_token(self.feed.id, ""))
        self.feed.action_new_token()
        self.assertFalse(Feed._get_feed_by_token(self.feed.id, token))
        self.feed.active = False
        self.assertFalse(Feed._get_feed_by_token(self.feed.id, self.feed.access_token))

    def test_cron_refreshes_due_feeds(self):
        self.env["innosynch.product.feed"].search([("id", "!=", self.feed.id)]).auto_refresh = False
        self.feed._cron_refresh_feeds()
        first = self.feed.last_generated
        self.assertTrue(first)
        self.feed._cron_refresh_feeds()
        self.assertEqual(self.feed.last_generated, first, "not due yet")
        old = fields.Datetime.now() - timedelta(hours=7)
        self.feed.last_generated = old
        self.feed._cron_refresh_feeds()
        self.assertGreater(self.feed.last_generated, old, "due after 6 hours")

    def test_translated_title(self):
        lang = self.env["res.lang"]._activate_lang("fr_FR")
        self.table.product_tmpl_id.update_field_translations("name", {"fr_FR": "Table en chêne"})
        self.feed.lang_id = lang
        item = self._items()["ISYT-TABLE"]
        self.assertEqual(item["title"], "Table en chêne")
        if lang != self.website.default_lang_id:
            self.assertIn(f"/{lang.url_code}/", item["link"])


@tagged("post_install", "-at_install")
class TestProductFeedHttp(HttpCase, FeedCommon):

    def test_public_url(self):
        path = f"/innosynch/feed/{self.feed.id}/{self.feed.access_token}/products.xml"
        response = self.url_open(path)
        self.assertEqual(response.status_code, 200)
        self.assertIn("application/xml", response.headers["Content-Type"])
        self.assertIn(b"Oak Table", response.content)
        wrong = self.url_open(f"/innosynch/feed/{self.feed.id}/wrong-token/products.xml")
        self.assertEqual(wrong.status_code, 404)
        missing = self.url_open(f"/innosynch/feed/999999/{self.feed.access_token}/products.xml")
        self.assertEqual(missing.status_code, 404)

    def test_feed_url_field(self):
        self.assertTrue(self.feed.feed_url.endswith(
            f"/innosynch/feed/{self.feed.id}/{self.feed.access_token}/products.xml"))
