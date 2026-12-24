"""Configure the account and replace an expired session."""
from datetime import datetime
from zoneinfo import ZoneInfo

import probatio

from homeassistant.config_entries import ConfigFlow
from homeassistant.data_entry_flow import section
from homeassistant.helpers import selector

from . import api
from .coordinator import (
    DEFAULT_DETAIL_PERIODS, DEFAULT_POLL_INTERVAL_HOURS, DOMAIN,
    MAX_DETAIL_PERIODS, QUERY_ERRORS, fetch_bills,
)

COOKIE_SELECTOR = selector.TextSelector(
    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
)
CREDENTIALS = {
    probatio.Required("cookie"): COOKIE_SELECTOR,
    probatio.Required("binding_no"): str,
}


def account_data(user_input, existing=None):
    """Map the grouped form to the existing flat config-entry format."""
    # Never reuse an existing session on another provider.
    provider = api.provider_key(user_input if existing is None else existing)
    existing = existing or {}
    statistics = user_input["statistics"]
    return {
        "provider": provider,
        "settle_acct_no": user_input["settle_acct_no"].strip(),
        "cookie": user_input.get("cookie", "").strip() or existing.get("cookie", ""),
        "binding_no": user_input.get("binding_no", "").strip() or existing.get("binding_no", ""),
        "start_month": statistics["start_year"] + statistics["start_month_choice"],
        "detail_periods": statistics["detail_periods"],
        "poll_interval_hours": user_input["poll_interval_hours"],
    }


class QhpConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def _validate(self, data):
        if not all(data.values()):
            return {"base": "missing_fields"}
        if any("\r" in value or "\n" in value for value in data.values()):
            return {"base": "invalid_fields"}
        account = data["settle_acct_no"]
        if len(account) != 8 or not account.isascii() or not account.isdigit():
            return {"settle_acct_no": "invalid_account_number"}
        if start := data.get("start_month"):
            try:
                if len(start) != 6 or not start.isascii() or not start.isdigit():
                    raise ValueError
                datetime.strptime(start, "%Y%m")
                if start > datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y%m"):
                    raise ValueError
            except ValueError:
                return {"base": "invalid_month"}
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
            data = account_data(user_input)
            if data["settle_acct_no"]:
                await self.async_set_unique_id(api.account_id(data))
                self._abort_if_unique_id_configured()
            errors = await self._validate(data)
            if not errors:
                return self.async_create_entry(
                    title=api.PROVIDERS[data["provider"]].name, data=data
                )
        return self._account_form("user", errors, user_input or {})

    async def async_step_reconfigure(self, user_input=None):
        entry = self._get_reconfigure_entry()
        errors = {}
        defaults = dict(entry.data)
        start = defaults.get("start_month", "")
        defaults.update(start_year=start[:4], start_month_choice=start[4:])
        if user_input is not None:
            data = account_data(user_input, entry.data)
            if any(other.entry_id != entry.entry_id
                   and other.unique_id == api.account_id(data)
                   for other in self._async_current_entries()):
                errors = {"settle_acct_no": "account_exists"}
            else:
                errors = await self._validate(data)
            if not errors:
                self.hass.config_entries.async_update_entry(entry, unique_id=api.account_id(data))
                return self.async_update_reload_and_abort(entry, data_updates=data)
            defaults.update(user_input)
        return self._account_form("reconfigure", errors, defaults)

    def _account_form(self, step, errors, defaults):
        now = datetime.now(ZoneInfo("Asia/Shanghai"))
        statistics = defaults.get("statistics", defaults)
        credentials = CREDENTIALS if step == "user" else {
            probatio.Optional("cookie", default=""): COOKIE_SELECTOR,
            probatio.Optional("binding_no", default=""): str,
        }
        provider_fields = {}
        if step == "user":
            provider_field = probatio.Required(
                "provider", description={"suggested_value": defaults["provider"]} if "provider" in defaults else {}
            )
            provider_fields[provider_field] = selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=list(api.PROVIDERS),
                    translation_key="provider",
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            )
        return self.async_show_form(
            step_id=step,
            data_schema=probatio.Schema({
                **provider_fields,
                probatio.Required(
                    "settle_acct_no",
                    description={"suggested_value": defaults.get("settle_acct_no", "")},
                ): str,
                **credentials,
                probatio.Required(
                    "poll_interval_hours",
                    default=defaults.get("poll_interval_hours", str(DEFAULT_POLL_INTERVAL_HOURS)),
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[str(hours) for hours in range(1, 25)],
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
                probatio.Required("statistics"): section(probatio.Schema({
                    probatio.Required(
                        "start_year", default=statistics.get("start_year") or str(now.year)
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[str(year) for year in range(now.year, 1999, -1)],
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    ),
                    probatio.Required(
                        "start_month_choice", default=statistics.get("start_month_choice") or "01"
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[f"{month:02d}" for month in range(1, 13)],
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    ),
                    probatio.Required(
                        "detail_periods",
                        default=statistics.get("detail_periods", str(DEFAULT_DETAIL_PERIODS)),
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[str(period) for period in range(1, MAX_DETAIL_PERIODS + 1)],
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    ),
                })),
            }),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        entry = self._get_reauth_entry()
        errors = {}
        if user_input is not None:
            data = {key: user_input[key].strip() for key in ("cookie", "binding_no")}
            errors = await self._validate({**entry.data, **data})
            if not errors:
                return self.async_update_reload_and_abort(entry, data_updates=data)
        return self.async_show_form(
            step_id="reauth_confirm", data_schema=probatio.Schema(CREDENTIALS), errors=errors
        )
