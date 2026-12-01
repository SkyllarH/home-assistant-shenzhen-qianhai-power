"""QHP bill query protocol."""
import base64
import json
import secrets
import string
import time
from datetime import datetime
from urllib.request import HTTPRedirectHandler, Request, build_opener

from Cryptodome.Cipher import PKCS1_v1_5
from Cryptodome.PublicKey import RSA
from gmssl import sm2, sm3

HOST = "qhp.qianhaipower.com"
ENDPOINT = "/wechatWeb/wx/serviceInvoke"
SERVICE = "rcvblList"
BILL_PATH = "/wechat/biArrearsRecord/rcvblList"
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


def call(service, body, headers, **extra_headers):
    request = Request(
        f"https://{HOST}{ENDPOINT}", data=json.dumps(body).encode(),
        headers={**headers, **extra_headers, "hyServiceName": service,
                 "Content-Type": "application/json"},
        method="POST",
    )
    with build_opener(NoRedirect()).open(request, timeout=15) as response:
        result = json.load(response)
    code = result.get("errcode", result.get("code"))
    if code != 0:
        if code == -401:
            raise SessionExpired()
        raise ValueError(f"{service}: code={code}，服务端拒绝了请求")
    return result


def query(fields, headers):
    config = call("getEncryptConfig", {}, headers)
    config = config.get("content") or config
    public_key = RSA.import_key(base64.b64decode(RSA_KEY))
    rsa_ciphertext = PKCS1_v1_5.new(public_key).encrypt(BILL_PATH.encode())
    route = base64.b64encode(rsa_ciphertext).decode()
    return query_pages(fields, headers, config, route)


def query_page(fields, headers, config, route):
    ticket = call("getRequestTicket", {"targetServiceName": SERVICE}, headers)["ticketId"]
    raw = {
        **fields, "ticketId": ticket, "timestamp": str(int(time.time())),
        "nonce": "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(32)),
    }
    sign = sm2_sign({**raw, "hyServiceName": SERVICE, "hyRequestUrl": route},
                    config["sm2PublicKey"])
    payload = {field: b64(value) for field, value in raw.items()}
    payload.update(sign=sign, hyServiceName=b64(SERVICE), hyRequestUrl=route)
    return call(SERVICE, payload, headers, hyRequestUrl=route)["content"]


def query_pages(fields, headers, config, route):
    fields = {**fields, "pageNo": "1"}
    content = query_page(fields, headers, config, route)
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
        content = query_page({**fields, "pageNo": str(page)}, headers, config, route)
        rows.extend(content.get("arrearInfo") or [])
    bills = [
        {"month": unb64(row["mon"]), "kWh": unb64(row["power"]),
         "CNY": unb64(row["totalMoney"]),
         "penalty": unb64(row["penaltyAmt"]) if row.get("penaltyAmt") else None}
        for row in rows
    ]
    return bills, total_rows, total_pages, arrears


