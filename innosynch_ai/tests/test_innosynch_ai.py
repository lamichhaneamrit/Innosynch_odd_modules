# Copyright 2026 Innosynch
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
import json
from unittest.mock import MagicMock, patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged

POST = "odoo.addons.innosynch_ai.models.ai_service.requests.post"
SLEEP = "odoo.addons.innosynch_ai.models.ai_service.time.sleep"


def fake_response(payload, status=200):
    response = MagicMock(status_code=status)
    response.json.return_value = payload
    response.text = json.dumps(payload)
    return response


def chat_answer(text):
    return fake_response({
        "choices": [{"message": {"content": text}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5},
    })


@tagged("post_install", "-at_install")
class TestInnosynchAi(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Connection = cls.env["innosynch.ai.connection"]
        cls.Connection.search([]).active = False  # ignore connections of the database
        cls.openai =cls.Connection.create({
            "name": "ChatGPT", "provider": "openai", "model_name": "gpt-5-mini", "api_key": "sk-test",
        })
        cls.env["ir.config_parameter"].sudo().set_param(
            "innosynch_ai.default_connection_id", cls.openai.id)
        cls.ai_user = new_test_user(
            cls.env, login="ai_user",
            groups="base.group_user,innosynch_ai.group_ai_user,product.group_product_manager")
        cls.plain_user = new_test_user(cls.env, login="plain_user", groups="base.group_user")
        cls.product = cls.env["product.template"].create({"name": "Oak Table", "list_price": 499})
        cls.service = cls.env["innosynch.ai.service"]

    # -- providers -------------------------------------------------------
    def test_openai_request_and_log(self):
        with patch(POST, return_value=chat_answer("Hello")) as post:
            text = self.service.with_user(self.ai_user).generate("Hi", purpose="test")
        self.assertEqual(text, "Hello")
        url = post.call_args.args[0]
        self.assertEqual(url, "https://api.openai.com/v1/chat/completions")
        self.assertEqual(post.call_args.kwargs["headers"]["Authorization"], "Bearer sk-test")
        log = self.env["innosynch.ai.log"].search([], limit=1)
        self.assertEqual((log.state, log.tokens_in, log.tokens_out), ("done", 10, 5))
        self.assertEqual(log.connection_id, self.openai)

    def test_anthropic_request(self):
        claude = self.Connection.create({
            "name": "Claude", "provider": "anthropic", "model_name": "claude-opus-5-5", "api_key": "k",
        })
        answer = fake_response({
            "content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": "Hallo"}],
            "stop_reason": "end_turn", "usage": {"input_tokens": 3, "output_tokens": 2},
        })
        with patch(POST, return_value=answer) as post:
            self.assertEqual(self.service.generate("Hi", connection=claude), "Hallo")
        headers, payload = post.call_args.kwargs["headers"], post.call_args.kwargs["json"]
        self.assertEqual(headers["anthropic-version"], "2026-10-21")
        self.assertEqual(payload["output_config"], {"effort": "low"})
        self.assertNotIn("temperature", payload)

    def test_anthropic_refusal(self):
        claude = self.Connection.create({"name": "C", "provider": "anthropic", "api_key": "k"})
        refusal = fake_response({"content": [], "stop_reason": "refusal", "usage": {}})
        with patch(POST, return_value=refusal), self.assertRaises(UserError):
            self.service.generate("Hi", connection=claude)

    def test_gemini_skips_thought_parts(self):
        gemini = self.Connection.create({"name": "G", "provider": "gemini", "api_key": "k"})
        answer = fake_response({
            "candidates": [{"content": {"parts": [{"text": "plan", "thought": True}, {"text": "Bonjour"}]}}],
            "usageMetadata": {"promptTokenCount": 4, "candidatesTokenCount": 1},
        })
        with patch(POST, return_value=answer):
            self.assertEqual(self.service.generate("Hi", connection=gemini), "Bonjour")

    def test_custom_openai_compatible_without_key(self):
        ollama = self.Connection.create({
            "name": "Ollama", "provider": "custom", "model_name": "llama3.3",
            "base_url": "http://ollama:11434/v1/",
        })
        with patch(POST, return_value=chat_answer("Hola")) as post:
            self.assertEqual(self.service.generate("Hi", connection=ollama), "Hola")
        self.assertEqual(post.call_args.args[0], "http://ollama:11434/v1/chat/completions")
        self.assertNotIn("Authorization", post.call_args.kwargs["headers"])

    def test_missing_key_explains_what_to_do(self):
        mistral = self.Connection.create({"name": "M", "provider": "mistral"})
        with self.assertRaisesRegex(UserError, "has no API key"):
            self.service.generate("Hi", connection=mistral)

    def test_retry_on_overload(self):
        responses = [fake_response({"error": {"message": "overloaded"}}, 503), chat_answer("OK")]
        with patch(POST, side_effect=responses) as post, patch(SLEEP):
            self.assertEqual(self.service.generate("Hi"), "OK")
        self.assertEqual(post.call_count, 2)

    def test_bad_key_message(self):
        with patch(POST, return_value=fake_response({"error": {"message": "invalid"}}, 401)):
            with self.assertRaisesRegex(UserError, "rejected the API key"):
                self.service.generate("Hi")

    # -- permissions and routing -----------------------------------------
    def test_user_without_ai_right_is_blocked(self):
        with patch(POST, return_value=chat_answer("x")), self.assertRaises(AccessError):
            self.service.with_user(self.plain_user).generate("Hi")

    def test_connection_limited_to_groups(self):
        self.openai.group_ids = self.env.ref("base.group_system")
        with patch(POST, return_value=chat_answer("x")), self.assertRaises(AccessError):
            self.service.with_user(self.ai_user).generate("Hi")

    def test_api_key_hidden_from_users(self):
        with self.assertRaises(AccessError):
            self.openai.with_user(self.ai_user).read(["api_key"])

    def test_feature_uses_its_own_connection(self):
        cheap = self.Connection.create({"name": "Cheap", "provider": "mistral", "api_key": "k"})
        self.env["ir.config_parameter"].sudo().set_param(
            "innosynch_ai.connection_order_summary_id", cheap.id)
        self.assertEqual(self.service._get_connection("order_summary"), cheap)
        self.assertEqual(self.service._get_connection("product_text"), self.openai)

    def test_archived_connection_falls_back(self):
        backup = self.Connection.create({"name": "Backup", "provider": "gemini", "api_key": "k"})
        self.openai.active = False
        self.assertEqual(self.service._get_connection("product_text"), backup)

    # -- features ---------------------------------------------------------
    def test_product_text_wizard(self):
        answer = chat_answer(json.dumps({
            "sales_description": "Solid oak table.",
            "shop_description_html": "<p>Solid <strong>oak</strong></p><script>x</script>",
        }))
        wizard = self.env["innosynch.ai.product.text.wizard"].with_user(self.ai_user).create({
            "product_tmpl_ids": [(6, 0, self.product.ids)], "lang": "en_US",
        })
        with patch(POST, return_value=answer):
            wizard.action_generate()
        self.assertEqual(wizard.result_sale, "Solid oak table.")
        wizard.action_apply()
        self.assertEqual(self.product.description_sale, "Solid oak table.")

    def test_translate_wizard_writes_each_language(self):
        for code in ("de_DE", "fr_FR"):
            self.env["res.lang"]._activate_lang(code)
        has_shop = "description_ecommerce" in self.product._fields
        vals = {"description_sale": "Solid oak table."}
        if has_shop:
            vals["description_ecommerce"] = "<p>Solid <strong>oak</strong> table</p><p>Made to last</p>"
        self.product.write(vals)
        de = {"name": "Eichentisch", "description_sale": "Massiver Eichentisch."}
        fr = {"name": "Table en chêne"}
        if has_shop:
            de["description_ecommerce"] = ["Massiver <strong>Eichen</strong>tisch", "Langlebig gebaut"]
            # injected markup must be rejected, the clean term is still written
            fr["description_ecommerce"] = ["Table en <a href='x'>chêne</a>", "Fait pour durer"]
        answer = chat_answer(json.dumps({"de_DE": de, "fr_FR": fr}))
        wizard = self.env["innosynch.ai.translate.wizard"].create({
            "product_tmpl_ids": [(6, 0, self.product.ids)], "source_lang": "en_US",
            "target_lang_ids": [(6, 0, self.env["res.lang"].search(
                [("code", "in", ("de_DE", "fr_FR"))]).ids)],
        })
        with patch(POST, return_value=answer):
            wizard.action_translate()
        self.assertEqual(self.product.with_context(lang="de_DE").name, "Eichentisch")
        self.assertEqual(self.product.with_context(lang="fr_FR").name, "Table en chêne")
        self.assertEqual(self.product.with_context(lang="en_US").name, "Oak Table")
        self.assertEqual(self.product.with_context(lang="de_DE").description_sale, "Massiver Eichentisch.")
        if has_shop:
            de_html = self.product.with_context(lang="de_DE").description_ecommerce
            self.assertIn("Massiver <strong>Eichen</strong>tisch", de_html)
            fr_html = self.product.with_context(lang="fr_FR").description_ecommerce
            self.assertNotIn("<a", fr_html)
            self.assertIn("Fait pour durer", fr_html)
            self.assertIn("Solid <strong>oak</strong> table",
                          self.product.with_context(lang="en_US").description_ecommerce)

    def test_parse_json_with_code_fence(self):
        self.assertEqual(self.service.parse_json('```json\n{"a": 1}\n```'), {"a": 1})
