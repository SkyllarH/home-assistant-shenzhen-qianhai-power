"""Offline provider tests. All values are synthetic and HTTP requests stay local."""
from io import BytesIO
import json
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, Mock, patch

import probatio

from custom_components.shenzhen_qianhai_power import api, config_flow, coordinator


class ProviderTests(TestCase):
    def setUp(self):
        self.form = {
            "settle_acct_no": "00000001",
            "cookie": "fixture-cookie",
            "binding_no": "fixture-binding",
            "poll_interval_hours": "6",
            "statistics": {
                "start_year": "2025", "start_month_choice": "01", "detail_periods": "1",
            },
        }

    def test_legacy_id_and_distinct_account_namespaces(self):
        legacy = {"settle_acct_no": self.form["settle_acct_no"]}
        self.assertEqual(api.account_id(legacy), "00000001")
        self.assertEqual(api.account_id(dict(legacy, provider="qianhai")), "00000001")
        self.assertEqual(api.account_id(dict(legacy, provider="zhaoshang")), "zhaoshang:00000001")

    def test_config_preserves_provider_and_polling_on_reconfigure(self):
        form = dict(self.form, provider="zhaoshang")
        data = config_flow.account_data(form)
        self.assertEqual(data["provider"], "zhaoshang")
        self.assertEqual(data["poll_interval_hours"], "6")
        edited = dict(form, provider="qianhai", cookie="", binding_no="")
        self.assertEqual(config_flow.account_data(edited, data), data)
        del data["provider"]
        self.assertEqual(config_flow.account_data(form, data)["provider"], "qianhai")

    def test_selector_only_on_new_entries(self):
        flow = config_flow.QhpConfigFlow()
        with patch.object(flow, "async_show_form", side_effect=lambda **kw: kw):
            setup = flow._account_form("user", {}, {})["data_schema"]
            edit = flow._account_form("reconfigure", {}, {})["data_schema"]
        self.assertEqual(setup(dict(self.form, provider="zhaoshang"))["provider"], "zhaoshang")
        with self.assertRaises(probatio.Invalid):
            setup(self.form)
        with self.assertRaises(probatio.Invalid):
            setup(dict(self.form, provider="other"))
        self.assertNotIn("provider", edit.schema)

    def test_unknown_provider_does_not_send_credentials(self):
        with patch.object(api, "build_opener") as opener:
            with self.assertRaises(ValueError):
                coordinator.fetch_bills(dict(self.form, provider="invalid"))
            opener.assert_not_called()

    def test_query_targets_are_isolated(self):
        for key, origin, page in (
            (None, "https://qhp.qianhaipower.com", "wechat"),
            ("zhaoshang", "https://wx.qianhaipower.com", "zswechat"),
            ("qianhai", "https://qhp.qianhaipower.com", "wechat"),
        ):
            with self.subTest(provider=key):
                data = dict(self.form, cookie=f"fixture-{key}")
                if key:
                    data["provider"] = key
                opener = Mock()
                row = {"mon": api.b64("202501"), "power": api.b64("7"),
                       "totalMoney": api.b64("4.2"), "userNo": api.b64("fixture")}
                replies = [
                    {"sm2PublicKey": "fixture"}, {"ticketId": "fixture"},
                    {"content": {"arrearInfo": [row], "owe": 0, "oweFlag": False}},
                    {"ticketId": "fixture"}, {"content": {"arrearDetailInfo": []}},
                ]
                opener.open.side_effect = [
                    BytesIO(json.dumps({"code": 0, **item}).encode()) for item in replies
                ]
                with (
                    patch.object(api, "build_opener", return_value=opener),
                    patch.object(api, "encrypted_route", return_value="fixture"),
                    patch.object(api, "sm2_sign", return_value="fixture"),
                ):
                    result = coordinator.fetch_bills(data, detail_periods=1)
                self.assertEqual(result["bills"][0]["kWh"], "7")
                self.assertEqual(result["bills"][0]["CNY"], "4.2")
                requests = [call.args[0] for call in opener.open.call_args_list]
                self.assertEqual([r.get_header("Hyservicename") for r in requests], [
                    "getEncryptConfig", "getRequestTicket", "rcvblList",
                    "getRequestTicket", "queryArrearageDetail",
                ])
                for request in requests:
                    self.assertEqual(request.full_url, f"{origin}/{page}Web/wx/serviceInvoke")
                    self.assertEqual(request.get_header("Origin"), origin)
                    self.assertEqual(request.get_header("Referer"), f"{origin}/{page}/")
                    self.assertEqual(request.get_header("Cookie"), data["cookie"])


class ReauthTests(IsolatedAsyncioTestCase):
    async def test_reauth_keeps_provider(self):
        flow = config_flow.QhpConfigFlow()
        entry = Mock(data={"provider": "zhaoshang"})
        with (
            patch.object(flow, "_get_reauth_entry", return_value=entry),
            patch.object(flow, "_validate", new=AsyncMock(return_value={})) as validate,
            patch.object(flow, "async_update_reload_and_abort") as update,
        ):
            fields = {"cookie": "new-fixture", "binding_no": "new-binding"}
            await flow.async_step_reauth_confirm(dict(fields, provider="qianhai"))
            validate.assert_awaited_once_with(dict(fields, provider="zhaoshang"))
            update.assert_called_once_with(entry, data_updates=fields)
