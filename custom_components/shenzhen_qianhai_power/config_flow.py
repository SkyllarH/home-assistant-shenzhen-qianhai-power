"""Configure the account and replace an expired session."""
from datetime import datetime
from zoneinfo import ZoneInfo

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow
from homeassistant.helpers import selector

from . import api
from .coordinator import (
    DEFAULT_DETAIL_PERIODS, DOMAIN, MAX_DETAIL_PERIODS, QUERY_ERRORS, fetch_bills,
)

CREDENTIALS = {
    vol.Required("cookie"): selector.TextSelector(
        selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
    ),
    vol.Required("binding_no"): str,
}


class QhpConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def _validate(self, data):
        if not all(data.values()):
            return {"base": "missing_fields"}
        if any("\r" in value or "\n" in value for value in data.values()):
            return {"base": "invalid_fields"}
        if start := data.get("start_month"):
            try:
                if len(start) != 6 or not start.isascii() or not start.isdigit():
                    raise ValueError
                datetime.strptime(start, "%Y%m")
                if start > datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y%m"):
                    raise ValueError
            except ValueError:
                return {"start_month_choice": "invalid_month"}
        try:
            await self.hass.async_add_executor_job(fetch_bills, data)
        except api.SessionExpired:
            return {"base": "invalid_auth"}
        except QUERY_ERRORS:
            return {"base": "cannot_connect"}
        return {}

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            data = {key: value.strip() for key, value in user_input.items()}
            data["start_month"] = data.pop("start_year") + data.pop("start_month_choice")
            data.setdefault("detail_periods", str(DEFAULT_DETAIL_PERIODS))
            if data["settle_acct_no"]:
                await self.async_set_unique_id(data["settle_acct_no"])
                self._abort_if_unique_id_configured()
            errors = await self._validate(data)
            if not errors:
                return self.async_create_entry(title="前海供电", data=data)
        return self._account_form("user", errors, user_input or {})

    async def async_step_reconfigure(self, user_input=None):
        entry = self._get_reconfigure_entry()
        errors = {}
        defaults = dict(entry.data)
        start = defaults.get("start_month", "")
        defaults.update(start_year=start[:4], start_month_choice=start[4:])
        if user_input is not None:
            data = {
                key: value.strip() or entry.data[key]
                for key, value in user_input.items()
                if key in ("cookie", "binding_no")
            }
            data["settle_acct_no"] = user_input["settle_acct_no"].strip()
            data["start_month"] = user_input["start_year"] + user_input["start_month_choice"]
            data["detail_periods"] = user_input.get(
                "detail_periods", entry.data.get("detail_periods", str(DEFAULT_DETAIL_PERIODS))
            )
            if any(other.entry_id != entry.entry_id
                   and other.unique_id == data["settle_acct_no"]
                   for other in self._async_current_entries()):
                errors = {"settle_acct_no": "account_exists"}
            else:
                errors = await self._validate(data)
            if not errors:
                self.hass.config_entries.async_update_entry(entry, unique_id=data["settle_acct_no"])
                return self.async_update_reload_and_abort(entry, data_updates=data)
            defaults.update(user_input)
        return self._account_form("reconfigure", errors, defaults)

    def _account_form(self, step, errors, defaults):
        now = datetime.now(ZoneInfo("Asia/Shanghai"))
        return self.async_show_form(
            step_id=step,
            data_schema=vol.Schema({
                vol.Required("settle_acct_no", description={"suggested_value": defaults.get("settle_acct_no", "")}): str,
                vol.Required("start_year", default=defaults.get("start_year") or str(now.year)): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[str(year) for year in range(now.year, 1999, -1)],
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Required("start_month_choice", default=defaults.get("start_month_choice") or "01"): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[f"{month:02d}" for month in range(1, 13)],
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Required(
                    "detail_periods", default=defaults.get("detail_periods", str(DEFAULT_DETAIL_PERIODS))
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[str(period) for period in range(1, MAX_DETAIL_PERIODS + 1)],
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
                **(CREDENTIALS if step == "user" else {
                    vol.Optional("cookie", default=""): next(iter(CREDENTIALS.values())),
                    vol.Optional("binding_no", default=""): str,
                }),
            }),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        entry = self._get_reauth_entry()
        errors = {}
        if user_input is not None:
            data = {key: value.strip() for key, value in user_input.items()}
            errors = await self._validate({**entry.data, **data})
            if not errors:
                return self.async_update_reload_and_abort(entry, data_updates=data)
        return self.async_show_form(
            step_id="reauth_confirm", data_schema=vol.Schema(CREDENTIALS), errors=errors
        )
