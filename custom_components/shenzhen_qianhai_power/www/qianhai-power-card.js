const name = "qianhai-power-card";
const editorName = "qianhai-power-card-editor";
const domain = "shenzhen_qianhai_power";
const iconUrl = "/shenzhen_qianhai_power/icon.png";
const words = {
  zh: {
    title: "前海供电", zhaoshang: "招商供电", latest: "最近出账", due: "当前待缴", paid: "已缴清", unpaid: "未缴清",
    usage: "最近一期用电", cost: "最近一期电费", total: "累计已出账用电",
    trend: "近 6 期用电", refresh: "刷新账单", refreshing: "正在刷新…",
    updated: "上次成功刷新", choose: "请选择账户", account: "账期实体", automatic: "自动识别",
    details: "最近一期账单明细", billTotal: "本期总用电量", tiers: "阶梯用电明细",
    tier: "阶梯档位", share: "用电占比", missingTiers: "暂未查到这期的阶梯明细。",
    missing: "请先配置前海供电，并启用「最近出账账期」实体。",
    unavailable: "账单暂不可用，请检查微信会话或稍后刷新。",
  },
  en: {
    title: "Qianhai Power", zhaoshang: "Zhaoshang Power", latest: "Latest bill", due: "Outstanding balance", paid: "Paid", unpaid: "Unpaid",
    usage: "Latest billed usage", cost: "Latest bill", total: "Total billed usage",
    trend: "Last 6 billing periods", refresh: "Refresh bills", refreshing: "Refreshing…",
    updated: "Last successful refresh", choose: "Select an account", account: "Billing period entity",
    automatic: "Automatic",
    details: "Latest bill details", billTotal: "Total billed usage", tiers: "Tiered usage breakdown",
    tier: "Tariff tier", share: "Usage share", missingTiers: "Tier details are unavailable for this bill.",
    missing: "Set up Qianhai Power and enable the latest billing period entity.",
    unavailable: "Bills are unavailable. Check the WeChat session or refresh later.",
  },
};

function labels(hass) {
  return hass?.language?.startsWith("zh") ? words.zh : words.en;
}

function accounts(hass) {
  return Object.entries(hass?.states ?? {}).filter(([id, state]) =>
    id.startsWith("sensor.") && (
      "account_summary" in state.attributes ||
      "tier_details" in state.attributes && Array.isArray(state.attributes.monthly_bills) ||
      hass.entities?.[id]?.platform === domain &&
        ["本期账期", "最近出账账期", "Latest billing period"].some(
          (name) => String(state.attributes.friendly_name ?? "").endsWith(name)
        )
    )
  );
}

function amount(value, unit, locale, minimumDigits = 2, maximumDigits = minimumDigits) {
  if (value === null || value === undefined || value === "" || !Number.isFinite(Number(value))) {
    return "—";
  }
  return `${new Intl.NumberFormat(locale, { minimumFractionDigits: minimumDigits, maximumFractionDigits: maximumDigits }).format(Number(value))} ${unit}`;
}

function updateAccountOptions(select, found, selected, text, placeholder) {
  const options = found.map(([id, state]) => {
    const summary = state.attributes.account_summary;
    const provider = summary?.provider === "zhaoshang" ? text.zhaoshang : text.title;
    const label = summary?.account_label || state.attributes.friendly_name || id;
    return [id, `${provider} · ${label}`];
  });
  if (selected && !options.some(([id]) => id === selected)) {
    options.push([selected, selected]);
  }
  select.replaceChildren(new Option(placeholder, ""));
  for (const [id, label] of options) select.add(new Option(label, id));
  select.value = selected || "";
  select.setAttribute("aria-label", text.account);
}

class QianhaiPowerCard extends HTMLElement {
  constructor() {
    super();
    this.config = {};
    this.account = "";
    this.refreshing = false;
    this.attachShadow({ mode: "open" }).innerHTML = `
      <style>
        :host { display: block; }
        [hidden] { display: none !important; }
        ha-card { overflow: hidden; }
        .wrap { padding: 20px; }
        header, footer, .balance-row { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
        h2, h3, p { margin: 0; }
        h2 { font-size: 20px; line-height: 1.2; }
        h3 { font-size: 13px; font-weight: 600; }
        .identity { display: flex; align-items: center; gap: 10px; }
        .icon { display: grid; place-items: center; width: 38px; height: 38px; flex: 0 0 38px;
          color: var(--primary-color); }
        .icon img { width: 100%; height: 100%; object-fit: contain; }
        .muted, small { color: var(--secondary-text-color); }
        #period, #message { margin-top: 5px; font-size: 13px; }
        select { max-width: 52%; }
        select, button { font: inherit; color: var(--primary-text-color); border: 1px solid var(--divider-color);
          border-radius: 10px; padding: 7px 10px; background: var(--card-background-color); }
        button { cursor: pointer; display: inline-flex; align-items: center; gap: 5px; white-space: nowrap; }
        button:disabled { opacity: .6; cursor: wait; }
        button ha-icon { --mdc-icon-size: 16px; }
        .balance { margin-top: 18px; padding: 16px; border-radius: 14px;
          background: color-mix(in srgb, var(--primary-color) 11%, var(--card-background-color)); }
        .amount { font-size: clamp(23px, 5vw, 32px); line-height: 1.25; font-weight: 650; overflow-wrap: anywhere; }
        .status { border-radius: 100px; font-size: 12px; font-weight: 600; padding: 4px 9px;
          text-align: center; background: var(--card-background-color); }
        .metrics { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; margin: 16px 0; }
        .metrics b { display: block; font-size: 15px; margin-top: 4px; overflow-wrap: anywhere; }
        .trend { border-top: 1px solid var(--divider-color); padding-top: 13px; }
        #bars { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); gap: 8px; margin-top: 8px; }
        .bar-group { display: grid; grid-template-rows: auto 60px auto; gap: 4px; align-items: end; text-align: center; }
        .bar-value { font-size: 11px; line-height: 1.2; font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }
        .bar { width: 58%; max-width: 32px; margin-inline: auto; border-radius: 5px 5px 2px 2px;
          background: color-mix(in srgb, var(--primary-color) 52%, var(--card-background-color)); }
        .bar-group:last-child .bar { background: var(--primary-color); }
        .bill-detail { margin-top: 16px; border: 1px solid var(--divider-color); border-radius: 12px; }
        .bill-detail summary { padding: 11px 12px; cursor: pointer; font-weight: 600; }
        .bill-detail-body { padding: 0 12px 12px; }
        .bill-total, .tier-heading { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }
        .bill-total { padding-block: 4px 10px; }
        .bill-detail h3 { margin: 6px 0; }
        #tier-list { list-style: none; padding: 0; margin: 0; }
        .tier-row { display: grid; gap: 6px; padding-block: 9px; border-top: 1px solid var(--divider-color); }
        .tier-heading strong { font-size: 13px; overflow-wrap: anywhere; }
        .tier-row meter { width: 100%; height: 10px; accent-color: var(--primary-color); }
        footer { margin-top: 15px; flex-wrap: wrap; }
        @media (max-width: 340px) {
          .wrap { padding: 14px; }
          .metrics { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        }
      </style>
      <ha-card>
        <div class="wrap">
          <header>
            <div class="identity">
              <span class="icon">
                <img id="brand-icon" alt="">
                <ha-icon id="icon-fallback" icon="mdi:lightning-bolt" hidden></ha-icon>
              </span>
              <div><h2 id="title"></h2><p class="muted" id="period"></p></div>
            </div>
            <select id="account" hidden></select>
          </header>
          <p id="message" class="muted" role="status" hidden></p>
          <div id="content" hidden>
            <div class="balance">
              <small id="due-label"></small>
              <div class="balance-row"><b class="amount" id="due"></b><span class="status" id="status" hidden></span></div>
            </div>
            <div class="metrics">
              <div><small id="usage-label"></small><b id="usage"></b></div>
              <div><small id="cost-label"></small><b id="cost"></b></div>
              <div><small id="total-label"></small><b id="total"></b></div>
            </div>
            <section class="trend" id="trend" hidden><h3 id="trend-label"></h3><div id="bars"></div></section>
            <details class="bill-detail" id="bill-details" hidden>
              <summary id="details-label"></summary>
              <div class="bill-detail-body">
                <div class="bill-total"><small id="bill-total-label"></small><b id="bill-total"></b></div>
                <h3 id="tiers-label"></h3>
                <small id="tiers-empty" hidden></small>
                <ul id="tier-list"></ul>
              </div>
            </details>
            <footer>
              <small id="updated"></small>
              <button type="button" id="refresh" hidden><ha-icon icon="mdi:refresh"></ha-icon><span></span></button>
            </footer>
          </div>
        </div>
      </ha-card>`;
    this.$ = (id) => this.shadowRoot.getElementById(id);
    const icon = this.$("brand-icon");
    icon.addEventListener("error", () => {
      this.iconFailed = true;
      icon.hidden = true;
      this.$("icon-fallback").hidden = false;
    });
    icon.src = iconUrl;
    this.$("account").addEventListener("change", (event) => {
      this.account = event.target.value;
      this.render();
    });
    this.$("refresh").addEventListener("click", () => this.refresh());
  }

  static getStubConfig() { return {}; }

  static getConfigElement() { return document.createElement(editorName); }

  setConfig(config) {
    this.config = config;
    this.render();
  }

  set hass(hass) {
    this.hassData = hass;
    this.render();
  }

  getCardSize() { return 5; }

  render() {
    const hass = this.hassData;
    if (!hass) return;
    const text = labels(hass);
    const locale = hass.locale?.language || hass.language || "zh-Hans";
    const found = accounts(hass);
    const selected = this.config.entity || this.account || (found.length === 1 ? found[0][0] : "");
    const entity = hass.states[selected];
    const record = entity?.attributes.account_summary ?? {};
    const bills = Array.isArray(entity?.attributes.monthly_bills) ? entity.attributes.monthly_bills : [];
    const latest = bills[0];
    const ready = entity && entity.state !== "unavailable";
    const zhaoshang = record.provider === "zhaoshang";
    this.$("title").textContent = zhaoshang ? text.zhaoshang : text.title;
    this.$("brand-icon").hidden = zhaoshang || !!this.iconFailed;
    this.$("icon-fallback").hidden = !this.$("brand-icon").hidden;
    this.$("period").textContent = ready && latest ? `${text.latest} · ${latest.month.slice(0, 4)}-${latest.month.slice(4)}` : "";
    const account = this.$("account");
    account.hidden = !!this.config.entity || found.length < 2;
    if (!account.hidden) updateAccountOptions(account, found, selected, text, text.choose);
    this.$("message").hidden = !!ready;
    this.$("message").textContent = selected ? text.unavailable : found.length > 1 ? text.choose : text.missing;
    this.$("content").hidden = !ready;
    if (!ready) return;
    const money = text === words.zh ? "元" : "CNY";
    this.$("due-label").textContent = text.due;
    this.$("due").textContent = amount(record.outstanding, money, locale);
    const status = this.$("status");
    status.hidden = typeof record.owe_flag !== "boolean";
    status.textContent = record.owe_flag ? text.unpaid : text.paid;
    this.$("usage-label").textContent = text.usage;
    this.$("usage").textContent = amount(latest?.kWh, "kWh", locale);
    this.$("cost-label").textContent = text.cost;
    this.$("cost").textContent = amount(latest?.CNY, money, locale);
    this.$("total-label").textContent = text.total;
    this.$("total").textContent = amount(record.total_kwh, "kWh", locale);
    this.renderTrend(bills, text, locale);
    this.renderBillDetails(latest, entity.attributes, text, money, locale);
    const time = new Date(record.last_refresh || NaN);
    this.$("updated").textContent = Number.isNaN(time.valueOf()) ? "" :
      `${text.updated} · ${new Intl.DateTimeFormat(locale, { dateStyle: "short", timeStyle: "short", timeZone: hass.config?.time_zone }).format(time)}`;
    const device = hass.entities?.[selected]?.device_id;
    this.refreshEntity = device && Object.entries(hass.entities).find(([id, entry]) =>
      id.startsWith("button.") && entry.device_id === device &&
      hass.states[id] && hass.states[id].state !== "unavailable" &&
      (entry.platform === domain ||
        ["刷新账单", "Refresh bills"].some(
          (label) => String(hass.states[id].attributes.friendly_name ?? "").endsWith(label)
        ))
    )?.[0];
    const refresh = this.$("refresh");
    refresh.hidden = !this.refreshEntity;
    refresh.disabled = this.refreshing;
    refresh.querySelector("span").textContent = this.refreshing ? text.refreshing : text.refresh;
  }

  renderTrend(bills, text, locale) {
    const points = bills.slice(0, 6).reverse().filter((bill) =>
      bill.kWh !== null && bill.kWh !== "" && Number.isFinite(Number(bill.kWh)) && Number(bill.kWh) >= 0
    );
    this.$("trend").hidden = !points.length;
    this.$("trend-label").textContent = `${text.trend} (kWh)`;
    const max = Math.max(1, ...points.map((bill) => Number(bill.kWh)));
    this.$("bars").replaceChildren(...points.map((bill) => {
      const group = document.createElement("div");
      group.className = "bar-group";
      group.title = `${bill.month.slice(0, 4)}-${bill.month.slice(4)} · ${amount(bill.kWh, "kWh", locale)}`;
      group.setAttribute("role", "img");
      group.setAttribute("aria-label", group.title);
      const bar = document.createElement("div");
      bar.className = "bar";
      bar.style.height = `${Math.max(2, 100 * Number(bill.kWh) / max)}%`;
      const quantity = document.createElement("span");
      quantity.className = "bar-value";
      quantity.textContent = new Intl.NumberFormat(locale, { maximumFractionDigits: 2 }).format(Number(bill.kWh));
      const label = document.createElement("small");
      label.textContent = bill.month.slice(4);
      group.append(quantity, bar, label);
      return group;
    }));
  }

  renderBillDetails(bill, attributes, text, money, locale) {
    this.$("bill-details").hidden = !bill;
    if (!bill) return;

    this.$("details-label").textContent = text.details;
    this.$("bill-total-label").textContent = text.billTotal;
    this.$("bill-total").textContent = amount(bill.kWh, "kWh", locale);
    this.$("tiers-label").textContent = text.tiers;
    const tiers = attributes.historical_details?.[bill.month]?.tiers ?? attributes.tier_details;
    const list = Array.isArray(tiers) ? tiers : [];
    this.$("tiers-empty").hidden = list.length > 0;
    this.$("tiers-empty").textContent = text.missingTiers;
    this.$("tier-list").replaceChildren(...list.map((tier, index) => {
      const item = document.createElement("li");
      item.className = "tier-row";
      const heading = document.createElement("div");
      heading.className = "tier-heading";
      const label = document.createElement("strong");
      label.textContent = tier.tier || `${text.tier} ${index + 1}`;
      const quantity = document.createElement("b");
      quantity.textContent = amount(tier.kwh, "kWh", locale);
      heading.append(label, quantity);
      item.append(heading);

      const share = tier.share_percent;
      const hasShare = Number.isFinite(share) && share >= 0 && share <= 100;
      const meta = document.createElement("small");
      meta.textContent = [
        hasShare ? `${text.share} ${amount(share, "%", locale, 0, 2)}` : "",
        amount(tier.price_cny_per_kwh, `${money}/kWh`, locale, 2, 8),
        amount(tier.amount_cny, money, locale),
      ].filter((value) => value && value !== "—").join(" · ");
      if (meta.textContent) item.append(meta);
      if (hasShare) {
        const distribution = document.createElement("meter");
        distribution.max = 100;
        distribution.value = share;
        distribution.setAttribute("aria-label", `${label.textContent} · ${text.share}`);
        item.append(distribution);
      }
      return item;
    }));
  }

  async refresh() {
    if (this.refreshing || !this.refreshEntity) return;
    this.refreshing = true;
    this.render();
    try {
      await this.hassData.callService("button", "press", {}, { entity_id: this.refreshEntity });
    } catch {
      // Home Assistant shows the service error.
    } finally {
      this.refreshing = false;
      this.render();
    }
  }
}

class QianhaiPowerCardEditor extends HTMLElement {
  constructor() {
    super();
    this.config = {};
    this.attachShadow({ mode: "open" }).innerHTML = `
      <style>
        label { display: grid; gap: 7px; }
        select { color: var(--primary-text-color); background: var(--card-background-color);
          font: inherit; padding: 9px; border: 1px solid var(--divider-color); border-radius: 8px; }
      </style>
      <label><span></span><select></select></label>`;
    this.select = this.shadowRoot.querySelector("select");
    this.select.addEventListener("change", () => {
      const config = { ...this.config };
      if (this.select.value) config.entity = this.select.value;
      else delete config.entity;
      this.dispatchEvent(new CustomEvent("config-changed", {
        detail: { config }, bubbles: true, composed: true,
      }));
    });
  }

  setConfig(config) {
    this.config = config;
    this.render();
  }

  set hass(hass) {
    this.hassData = hass;
    this.render();
  }

  render() {
    const text = labels(this.hassData);
    this.shadowRoot.querySelector("span").textContent = text.account;
    updateAccountOptions(this.select, accounts(this.hassData), this.config.entity, text, text.automatic);
  }
}

if (!customElements.get(name)) {
  customElements.define(name, QianhaiPowerCard);
  customElements.define(editorName, QianhaiPowerCardEditor);
  window.customCards ??= [];
  window.customCards.push({
    type: name,
    name: "前海供电 · Qianhai Power",
    description: "最近账单、待缴金额和历史用电",
    preview: true,
    documentationURL: "https://github.com/SkyllarH/home-assistant-shenzhen-qianhai-power/blob/main/docs/README.md",
  });
}
