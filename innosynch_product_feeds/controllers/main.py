# Copyright 2026 Innosynch
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
from odoo import http
from odoo.http import request

CONTENT_TYPES = {
    "xml": "application/xml; charset=utf-8",
    "csv": "text/csv; charset=utf-8",
}


class InnosynchProductFeedController(http.Controller):

    @http.route("/innosynch/feed/<int:feed_id>/<string:token>/<string:filename>",
                type="http", auth="public", methods=["GET", "HEAD"], csrf=False,
                sitemap=False, save_session=False)
    def product_feed(self, feed_id, token, filename, **kwargs):
        """Public feed file for Google, Meta and other tools. The secret token in
        the URL is the only access check, so an unknown feed and a wrong token
        both answer 404 and reveal nothing."""
        feed = request.env["innosynch.product.feed"]._get_feed_by_token(feed_id, token)
        if not feed:
            raise request.not_found()
        content = feed._get_content()
        return request.make_response(content, headers=[
            ("Content-Type", CONTENT_TYPES[feed.file_format]),
            ("Content-Disposition", f'inline; filename="{feed.feed_filename}"'),
            ("Cache-Control", "no-store"),
            ("X-Robots-Tag", "noindex"),
        ])
