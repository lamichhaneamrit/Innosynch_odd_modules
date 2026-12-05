# Innosynch Product Feeds for Odoo 19

![Innosynch Product Feeds](static/description/banner.png)

Publish your Odoo products to **Facebook & Instagram Shops (Meta)**, **Google Shopping
(Google Merchant Center)** and any **price comparison site or marketplace** that reads CSV or XML.

You create a feed in Odoo and paste its secret URL into the channel once. Prices, discounts,
stock, images and texts then stay up to date automatically.

- Free and open source (LGPL-3)
- Odoo 19, Community and Enterprise
- No extra Python packages, no external service, no subscription

---

## Contents

1. [Features](#features)
2. [Installation](#installation)
3. [Create your first feed](#create-your-first-feed)
4. [Connect the channel](#connect-the-channel)
5. [What is in the feed](#what-is-in-the-feed)
6. [Prices, discounts and taxes](#prices-discounts-and-taxes)
7. [Stock](#stock)
8. [Product settings and Google categories](#product-settings-and-google-categories)
9. [Issues report](#issues-report)
10. [Security](#security)
11. [Troubleshooting](#troubleshooting)
12. [For developers](#for-developers)
13. [License](#license)

---

## Features

| Feature | What it does |
|---|---|
| **Three channels** | Google Merchant Center, Meta (Facebook & Instagram) and "Other" (a neutral format for price comparison sites, marketplaces and your own tools). Each follows the column names and values its channel expects. |
| **XML or CSV** | Google and Meta get the standard RSS 2.0 XML with the `g:` namespace, or CSV. "Other" gets a plain `<products>` XML, or CSV. |
| **Prices with VAT** | Prices include taxes by default, as required in the EU. Uses any pricelist and currency. |
| **Discounts** | When the pricelist is lower than the sales price, the feed sends both, so ads and shops show the old price crossed out. |
| **Live stock** | In stock or out of stock from the free quantity, optionally for one warehouse. Meta also gets the quantity. |
| **Variants** | One item per variant, grouped with `item_group_id`, each with its own title, link, image and barcode. |
| **Images** | Main image plus up to 10 extra images from the product's extra media. |
| **Languages** | One feed per language: translated titles and descriptions, links to the shop in that language. |
| **Product filter** | Choose the products with Odoo's normal filter editor, e.g. only one category or brand. |
| **Identifiers** | Barcode as GTIN (EAN/UPC, with check-digit validation), internal reference as MPN, brand per product or per feed. |
| **Google categories** | Set the Google product category once on a website category; subcategories and products inherit it. |
| **Automatic refresh** | Feeds are rebuilt in the background at the interval you choose. |
| **Issues report** | After each run, a list of products that Google or Meta will probably reject, and why. |
| **Secret URL** | Every feed has its own secret link. Generate a new one with one click if it ever leaks. |

---

## Installation

1. Copy the folder `innosynch_product_feeds` into your Odoo addons folder
   (for Docker: the folder mounted to `/mnt/extra-addons`).
2. Restart Odoo.
3. Go to **Apps**, click **Update Apps List**, search for **Innosynch Product Feeds** and click **Activate**.

The module needs **eCommerce** (`website_sale`) and **Inventory** (`stock`). Odoo installs them if needed.

---

## Create your first feed

Go to **Website > eCommerce > Products > Product Feeds**
(also in **Sales > Configuration > Product Feeds**) and click **New**.

![Product feeds](static/description/screenshots/01_feeds_list.png)

1. Give it a name, e.g. *Google Shopping Germany*.
2. Choose the **Channel** and **File Format**. XML is the safe default for Google and Meta.
3. Choose the **Language** and **Pricelist** of the country you target.
4. Save. The **Feed URL** appears at the top. Click **Generate Now** to build the file right away.

![Google feed](static/description/screenshots/02_feed_google.png)

**One feed per channel and country.** Selling in Germany and France on Google and Meta?
Create four feeds: Google DE, Google FR, Meta DE, Meta FR, each with its language and pricelist.

![Meta feed](static/description/screenshots/04_feed_meta.png)

---

## Connect the channel

Copy the **Feed URL** with the copy button and paste it into the channel. The channel fetches
the URL on its own schedule; there is nothing to upload by hand.

| Channel | Where to paste the URL |
|---|---|
| **Google Merchant Center** | Products > Add products > Add products from a file > enter a link to your file (scheduled fetch). Choose daily. |
| **Meta Commerce Manager** | Catalog > Data sources > Add items > Data feed > Use a URL > scheduled feed. Choose hourly or daily. |
| **Price comparison sites / marketplaces** | In their merchant or partner portal, usually under "product feed", "CSV import" or "data feed URL". |

The exact menu names of Google and Meta change from time to time. Look for "scheduled feed" or "file URL".

This is what Google receives:

![Google XML](static/description/screenshots/05_google_xml.png)

---

## What is in the feed

| Column | Google | Meta | Other | Source in Odoo |
|---|:-:|:-:|:-:|---|
| `id` | ✓ | ✓ | ✓ | Database ID of the variant (never changes, even if you change the reference) |
| `sku` | | | ✓ | Internal reference |
| `item_group_id` | ✓ | ✓ | ✓ | Product template, only for products with several variants |
| `title` | ✓ | ✓ | ✓ | Product name with variant values, in the feed language (max 150 characters) |
| `description` | ✓ | ✓ | ✓ | eCommerce description as plain text, else sales description, else name (max 5000) |
| `link` | ✓ | ✓ | ✓ | Product page on your website, with the variant selected |
| `image_link` | ✓ | ✓ | ✓ | Variant image |
| `additional_image_link` | ✓ | ✓ | ✓ | Extra media of the variant and product (up to 10) |
| `availability` | ✓ | ✓ | ✓ | See [Stock](#stock) |
| `quantity_to_sell_on_facebook` / `quantity` | | ✓ | ✓ | Free quantity, only for tracked products |
| `price`, `sale_price` | ✓ | ✓ | ✓ | See [Prices](#prices-discounts-and-taxes). Google and Meta: `119.00 EUR`; Other: `119.00` plus a `currency` column |
| `brand` | ✓ | ✓ | ✓ | Brand of the product, else the feed's default brand |
| `gtin` | ✓ | ✓ | ✓ | Barcode, only if it is a valid EAN/UPC/GTIN |
| `mpn` | ✓ | ✓ | ✓ | Internal reference |
| `identifier_exists` | ✓ | | | `no` when the product has neither a GTIN nor an MPN |
| `condition` | ✓ | ✓ | ✓ | New, refurbished or used (product setting) |
| `google_product_category` | ✓ | ✓ | ✓ | Product setting, else the website category or its parents |
| `product_type` / `category` | ✓ | ✓ | ✓ | Website category path, e.g. `Furniture > Tables` |
| `shipping_weight` / `weight` | ✓ | ✓ | ✓ | Product weight with unit |
| `custom_label_0` / `tags` | ✓ | ✓ | ✓ | Product tags, for campaign filters in Google Ads and Meta |

**Which products?** Only products that are **published** on the website, **can be sold**,
belong to the website's company and are not excluded. On top of that, the **Product Filter**
on the feed narrows the list down. Products without a price are left out and reported.

The **Products** button on the feed opens exactly the products of the feed.

---

## Prices, discounts and taxes

- **Pricelist:** the feed uses the pricelist you choose, with all its rules and its currency.
- **Taxes:** with **Prices Including Taxes** (default), prices contain the product's sales taxes.
  This is required by Google and Meta in the EU and most countries. Uncheck it only for the US,
  Canada or business customers. It works whether your taxes are included in the product price or not.
- **Discounts:** with **Show Discounts as Sale Price** (default), when the pricelist price is lower than
  the product's sales price, the feed sends `price` = sales price and `sale_price` = pricelist price.
  Uncheck it to always send only the pricelist price.

Example: sales price 100.00, VAT 19 %, pricelist 10 % off → `price 119.00 EUR`, `sale_price 107.10 EUR`.

---

## Stock

| Product | Availability |
|---|---|
| Not tracked in inventory (consumable, service) | Always in stock |
| Tracked, free quantity > 0 | In stock, with the quantity |
| Tracked, no stock, **Sell when Out-of-Stock** checked | In stock, without quantity, because your shop still sells it |
| Tracked, no stock, **Sell when Out-of-Stock** unchecked | Out of stock |

- **List Out-of-Stock Products** (default on): send them as *out of stock*. Google and Meta pause their
  ads but keep their history. Uncheck it to leave them out of the feed instead.
- **Stock From Warehouse:** count stock in one warehouse only, e.g. the one that ships to that country.

---

## Product settings and Google categories

On the product form, **Sales** tab, section **Product Feeds**:

![Product settings](static/description/screenshots/06_product_feed_settings.png)

| Field | Use |
|---|---|
| **Exclude from Product Feeds** | Never list this product in any feed |
| **Brand** | Brand for this product. Empty: the feed's default brand |
| **Condition** | New, refurbished or used |
| **Google Product Category** | Overrides the category of the website category |

**Google product category:** set it once on the **website category**
(**Website > eCommerce > Products > eCommerce Categories**). Use the ID (e.g. `6392`) or the full path
(e.g. `Furniture > Office Furniture > Desks`) from
[Google's product taxonomy](https://support.google.com/merchants/answer/6324436).
Subcategories without their own value use the value of their parent.

![Google category](static/description/screenshots/07_category_google.png)

---

## Issues report

After each run, the **Issues** tab lists products that the channel will probably reject or show
with warnings: no image, no price, invalid barcode, no identifiers (Google). Fix them in Odoo;
the next refresh sends the corrected data.

![Issues](static/description/screenshots/03_feed_issues.png)

---

## Security

- The feed URL contains a long random secret. Without it, the URL answers *404 Not Found*,
  exactly like a feed that does not exist. Archived feeds answer *404* too.
- The feed contains only data that your public shop shows anyway: published products, prices, stock status.
- **New Secret URL** creates a new secret; the old URL stops working at once. Then paste the new URL into the channel.
- Feeds are managed by **Sales / Administrator** and **Website / Editor and Designer** users.
- Feed files are not indexed by search engines (`X-Robots-Tag: noindex`).

---

## Troubleshooting

| Problem | What to do |
|---|---|
| A product is missing | It must be published, *Can be Sold*, have a price above 0, not be excluded, and match the feed's product filter. Use the **Products** button on the feed to check. |
| Links or images point to `localhost` | Set the website's **Domain** (Website > Configuration > Settings), or the system parameter `web.base.url`, to your public address. |
| Google says "price mismatch" | The feed's pricelist, taxes or currency differ from what the shop shows to visitors from that country. Use the same pricelist as the website and keep **Prices Including Taxes** on in the EU. |
| Google says "missing GTIN" | Fill the product barcode with the manufacturer's EAN. Own products without EAN: fill the internal reference and the brand. |
| Changes take time to appear | The feed is rebuilt at its refresh interval, and the channel fetches it on its own schedule. Click **Generate Now**, then *Fetch now* in the channel. |
| Very large catalogues | The refresh runs in the background (scheduled action *Innosynch Product Feeds: refresh feeds*). The URL always serves the last built file instantly. |

---

## For developers

Feeds are records of `innosynch.product.feed`. Each run calls `_isy_feed_item_values(product)` per
variant; override it to add or change columns:

```python
class InnosynchProductFeed(models.Model):
    _inherit = "innosynch.product.feed"

    def _isy_feed_item_values(self, product):
        values, problems = super()._isy_feed_item_values(product)
        if values and self.channel == "google":
            values["custom_label_1"] = product.product_tmpl_id.categ_id.name
        return values, problems
```

Add the column to `CHANNEL_KEYS` in `models/product_feed.py` if it is new for the channel.

| Path | Content |
|---|---|
| `models/product_feed.py` | Feed settings, product selection, prices, stock, XML/CSV rendering, cron |
| `controllers/main.py` | Public route `/innosynch/feed/<id>/<token>/products.<xml\|csv>` |
| `models/product_template.py`, `models/product_public_category.py` | Brand, condition, exclusion, Google category |
| `tests/` | 23 tests: channels, formats, prices, taxes, discounts, stock, variants, languages, security, HTTP |

Run the tests:

```bash
odoo -d <db> -u innosynch_product_feeds --test-tags /innosynch_product_feeds --stop-after-init
```

---

## License

Copyright 2026 Innosynch.
Licensed under the GNU Lesser General Public License v3.0 or later (LGPL-3). See [LICENSE](LICENSE).

Google, Google Shopping, Google Merchant Center, Meta, Facebook and Instagram are trademarks of
their owners. This module is not affiliated with or endorsed by them.

---

## Custom development

Need a marketplace connector, a 3PL integration or another Odoo customization? **Innosynch**
builds Odoo modules for companies across Europe. Visit **[innosynch.com](https://innosynch.com)**.
