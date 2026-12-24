"""QHP bill query protocol."""
import base64
import json
import secrets
import string
import time
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from Cryptodome.Cipher import PKCS1_v1_5
from Cryptodome.PublicKey import RSA
from gmssl import sm2, sm3


@dataclass(frozen=True)
class Provider:
    name: str
    origin: str
    endpoint: str
    referer: str


DEFAULT_PROVIDER = "qianhai"
PROVIDERS = {
    "qianhai": Provider(
        "前海供电", "https://qhp.qianhaipower.com", "/wechatWeb/wx/serviceInvoke", "/wechat/"
    ),
    "zhaoshang": Provider(
        "招商供电", "https://wx.qianhaipower.com", "/zswechatWeb/wx/serviceInvoke", "/zswechat/"
    ),
}


def provider_key(data):
    """Only entries predating provider selection may omit the key."""
    key = data.get("provider", DEFAULT_PROVIDER)
    if key not in PROVIDERS:
        raise ValueError("Unknown power provider")
    return key


def account_id(data):
    """Keep existing Qianhai entry IDs and scope new providers separately."""
    key = provider_key(data)
    number = data["settle_acct_no"]
    return number if key == DEFAULT_PROVIDER else f"{key}:{number}"


@dataclass(frozen=True)
class BillSession:
    provider: Provider
    cookie: str = field(repr=False)
    binding_no: str = field(repr=False)

    @classmethod
    def from_config(cls, data):
        return cls(PROVIDERS[provider_key(data)], data["cookie"], data["binding_no"])


SERVICE = "rcvblList"
BILL_PATH = "/wechat/biArrearsRecord/rcvblList"
DETAIL_SERVICE = "queryArrearageDetail"
DETAIL_PATH = "/wechat/biArrearsRecord/rcvblDetail"
RSA_KEY = (
    "MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQCbLIEre5wiSriqqxRb1fPsdgB0EBNr"
    "NUu8Cq+uFDntMI9YvMcNScKym1E582yNK9K0v4pacCQ4U5+OqcmagLrj6pBqNo/yy7"
    "RdMVy2bQdDsvkgJovK6Rz+iiw/Raqrhkl052Z+4iieQkbSXOKeXPX/610SEynqg07YC"
    "ZXmJT2M2QIDAQAB"
)
USER_AGENT = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36 NetType/WIFI "
              "MicroMessenger/7.0.20.1781(0x6700143B) MacWechat/3.8.7(0x13080712) "
              "UnifiedPCMacWechat(0xf2642050) XWEB/26154 Flue")


class SessionExpired(Exception):
    """The service rejected the current session."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def b64(text):
    return base64.b64encode(text.encode()).decode()


def unb64(text):
    return base64.b64decode(text, validate=True).decode()


def sm2_sign(fields, public_hex):
    point = bytes.fromhex(public_hex)
    if len(point) == 65 and point[0] == 4:
        point = point[1:]
    if len(point) != 64:
        raise ValueError("Invalid SM2 public key")
    curve = sm2.default_ecc_table
    modulus = int(curve["p"], 16)
    x = int.from_bytes(point[:32], "big")
    y = int.from_bytes(point[32:], "big")
    if x >= modulus or y >= modulus or (
        y*y - x*x*x - int(curve["a"], 16)*x - int(curve["b"], 16)
    ) % modulus:
        raise ValueError("SM2 public key is not on the curve")

    canonical = "&".join(f"{key}={fields[key]}" for key in sorted(fields)
                         if key != "sign" and fields[key] != "")
    message = b64(canonical).encode()
    cipher = sm2.CryptSM2(private_key="", public_key=point.hex(), mode=0)
    for _ in range(4):
        scalar = secrets.randbelow(int(curve["n"], 16) - 1) + 1
        c1 = cipher._kg(scalar, curve["g"])
        shared = cipher._kg(scalar, point.hex())
        mask = bytes.fromhex(sm3.sm3_kdf(shared.encode(), len(message)))
        if any(mask):
            c2 = bytes(a ^ b for a, b in zip(message, mask)).hex()
            shared_bytes = bytes.fromhex(shared)
            c3 = sm3.sm3_hash(list(shared_bytes[:32] + message + shared_bytes[32:]))
            return "04" + c1 + c2 + c3
    raise ValueError("Could not generate SM2 ciphertext")


def call(service, body, session: BillSession, **extra_headers):
    provider = session.provider
    request = Request(
        provider.origin + provider.endpoint, data=json.dumps(body).encode(),
        headers={
            **extra_headers, "hyServiceName": service, "Content-Type": "application/json",
            "User-Agent": USER_AGENT, "Origin": provider.origin,
            "Referer": provider.origin + provider.referer,
            "Cookie": session.cookie, "bindingNo": session.binding_no,
        },
        method="POST",
    )
    try:
        with build_opener(NoRedirect()).open(request, timeout=15) as response:
            result = json.load(response)
    except HTTPError as err:
        if err.code == 401:
            raise SessionExpired() from err
        raise
    code = result.get("errcode", result.get("code"))
    if code in (-401, "-401"):
        raise SessionExpired()
    if code not in (0, "0"):
        raise ValueError(f"{service}: code={code}，服务端拒绝了请求")
    return result


def query(fields, session, *, detail_periods=0, detail_cache=None):
    config = call("getEncryptConfig", {}, session)
    config = config.get("content") or config
    bills, total_rows, total_pages, arrears = query_pages(
        fields, session, config, encrypted_route(BILL_PATH)
    )
    if detail_periods:
        arrears["detail_cache"] = query_details(
            bills, fields, session, config, detail_periods, detail_cache or {}
        )
    return bills, total_rows, total_pages, arrears


def encrypted_route(path):
    public_key = RSA.import_key(base64.b64decode(RSA_KEY))
    ciphertext = PKCS1_v1_5.new(public_key).encrypt(path.encode())
    return base64.b64encode(ciphertext).decode()


def query_page(fields, session, config, route, service=SERVICE):
    ticket = call("getRequestTicket", {"targetServiceName": service}, session)["ticketId"]
    raw = {
        **fields, "ticketId": ticket, "timestamp": str(int(time.time())),
        "nonce": "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(32)),
    }
    sign = sm2_sign({**raw, "hyServiceName": service, "hyRequestUrl": route},
                    config["sm2PublicKey"])
    payload = {field: b64(value) for field, value in raw.items()}
    payload.update(sign=sign, hyServiceName=b64(service), hyRequestUrl=route)
    return call(service, payload, session, hyRequestUrl=route)["content"]


def query_pages(fields, session, config, route):
    fields = {**fields, "pageNo": "1"}
    content = query_page(fields, session, config, route)
    rows = list(content.get("arrearInfo") or [])
    arrears = {"owe": content.get("owe"), "owe_flag": content.get("oweFlag")}
    page_info = content.get("pageInfo") or {}
    total_pages = int(content.get("totalPage") or page_info.get("allPageNum") or 1)
    total_rows = content.get("totalNum")
    if total_rows is None:
        total_rows = page_info.get("allRowNum")
    if total_pages > 12:
        raise ValueError("Unexpected number of bill pages")
    for page in range(2, total_pages + 1):
        content = query_page({**fields, "pageNo": str(page)}, session, config, route)
        rows.extend(content.get("arrearInfo") or [])
    bills = [
        {"month": unb64(row["mon"]), "kWh": unb64(row["power"]),
         "CNY": unb64(row["totalMoney"]),
         "penalty": unb64(row["penaltyAmt"]) if row.get("penaltyAmt") else None,
         "user": row.get("userNo")}
        for row in rows
    ]
    return bills, total_rows, total_pages, arrears


def query_details(bills, fields, session, config, periods, cached):
    """Refresh the latest month and fetch missing or changed older details."""
    grouped = {}
    for bill in bills:
        grouped.setdefault(bill["month"], []).append(bill)
    months = sorted(grouped, reverse=True)[:periods]
    if not months:
        return {}
    route = encrypted_route(DETAIL_PATH)
    revisions = {}
    details = {}
    for month in months:
        fingerprints = sorted(json.dumps(bill, sort_keys=True) for bill in grouped[month])
        revision = sha256(json.dumps(fingerprints).encode()).hexdigest()
        revisions[month] = revision
        previous = cached.get(month)
        if previous and previous["revision"] == revision:
            details[month] = previous
    for index, month in enumerate(months):
        if index and month in details:
            continue
        monthly_bills = grouped[month]
        users = {bill["user"] for bill in monthly_bills if bill["user"]}
        if not users:
            continue
        try:
            rows = []
            for user in sorted(users):
                content = query_page(
                    {"amtYm": month, "payType": fields["payType"], "userNo": unb64(user)},
                    session, config, route, DETAIL_SERVICE,
                )
                matching = [
                    row for row in content.get("arrearDetailInfo") or []
                    if str(row.get("amtYm")) == month
                ]
                if not matching:
                    break
                rows.extend(matching)
            else:
                details[month] = {
                    "revision": revisions[month],
                    "detail": format_detail(month, rows),
                }
        except SessionExpired:
            break
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    return details


def number(value):
    try:
        value = Decimal(str(value))
    except InvalidOperation:
        return None
    return value if value.is_finite() else None


def format_detail(month, rows):
    readings = []
    tiers = []
    categories = set()
    for row in rows:
        if str(row.get("amtYm")) != month:
            continue
        if row.get("elecSort"):
            categories.add(row["elecSort"])
        dates = {}
        for key, source in (("date", "readDate"), ("previous_date", "ltMrDate")):
            try:
                dates[key] = date.fromisoformat(row[source]).isoformat()
            except (KeyError, TypeError, ValueError):
                dates[key] = None
        for meter in row.get("caReadInfos") or []:
            readings.append({
                **dates,
                "previous_reading": meter.get("ltMeterData"),
                "reading": meter.get("ttMeterNum"),
                "multiplier": meter.get("totalFactor"),
            })
        if dates["date"] and not row.get("caReadInfos"):
            readings.append(dates)
        for tier in row.get("stepInfos") or []:
            tiers.append({
                "tier": tier.get("stepSort"),
                "kwh": number(tier.get("totalPq")),
                "price_cny_per_kwh": tier.get("prc"),
                "amount_cny": tier.get("totalAmt"),
            })
    total = sum(tier["kwh"] for tier in tiers if tier["kwh"] is not None)
    for tier in tiers:
        kwh = tier["kwh"]
        tier["share_percent"] = (
            float(round(kwh * 100 / total, 2)) if total > 0 and kwh is not None else None
        )
        tier["kwh"] = str(kwh) if kwh is not None else None
    return {"month": month, "categories": sorted(categories), "readings": readings, "tiers": tiers}
