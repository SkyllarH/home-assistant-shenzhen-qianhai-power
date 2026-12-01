#!/usr/bin/env python3
"""Query QHP monthly bills using an existing, authorized WeChat session."""
import argparse
import base64
import getpass
import json
import os
import secrets
import string
import subprocess
import time
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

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
SM2_SPKI_PREFIX = bytes.fromhex("3059301306072a8648ce3d020106082a811ccf5501822d034200")
BUSINESS_FIELDS = ("payType", "settleAcctNo", "amtYmFrom", "amtYmTo", "pageNo", "pageNum")
USER_AGENT = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36 NetType/WIFI "
              "MicroMessenger/7.0.20.1781(0x6700143B) MacWechat/3.8.7(0x13080712) "
              "UnifiedPCMacWechat(0xf2642050) XWEB/26154 Flue")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def b64(text):
    return base64.b64encode(text.encode()).decode()


def unb64(text):
    return base64.b64decode(text, validate=True).decode()


def capture_inputs(path):
    from mitmproxy import http, io

    latest = None
    with path.open("rb") as source:
        for flow in io.FlowReader(source).stream():
            if not isinstance(flow, http.HTTPFlow) or flow.response is None:
                continue
            req = flow.request
            if (req.pretty_host, req.path, req.headers.get("hyServiceName")) != (
                HOST, ENDPOINT, SERVICE
            ):
                continue
            if json.loads(flow.response.get_text()).get("code") != 0:
                continue
            if not req.headers.get("Cookie") or not req.headers.get("bindingNo"):
                continue
            body = json.loads(req.get_text())
            latest = (
                {field: unb64(body[field]) for field in BUSINESS_FIELDS},
                {name: req.headers[name] for name in
                 ("Cookie", "bindingNo", "User-Agent", "Origin", "Referer")
                 if name in req.headers},
            )
    if latest is None:
        raise ValueError("抓包中没有找到带会话的成功账单查询")
    return latest


def openssl_encrypt(public_key, plaintext, *options):
    with TemporaryDirectory() as directory:
        key_file = Path(directory) / "public.der"
        key_file.write_bytes(public_key)
        result = subprocess.run(
            [os.environ.get("QHP_OPENSSL", "openssl"), "pkeyutl", "-encrypt",
             "-pubin", "-keyform", "DER", "-inkey", str(key_file), *options],
            input=plaintext, capture_output=True, timeout=10,
        )
    if result.returncode:
        raise ValueError("OpenSSL 加密失败，请确认 openssl 支持 RSA 和 SM2")
    return result.stdout


def der_value(data, offset, tag):
    if data[offset] != tag:
        raise ValueError("OpenSSL 返回的 SM2 密文格式异常")
    size = data[offset + 1]
    start = offset + 2
    if size & 0x80:
        width = size & 0x7f
        size = int.from_bytes(data[start:start + width], "big")
        start += width
    return data[start:start + size], start + size


def sm2_sign(fields, public_hex):
    point = bytes.fromhex(public_hex)
    if len(point) == 64:
        point = b"\x04" + point
    if len(point) != 65 or point[0] != 4:
        raise ValueError("SM2 公钥格式异常")
    canonical = "&".join(f"{key}={fields[key]}" for key in sorted(fields)
                         if key != "sign" and fields[key] != "")
    der = openssl_encrypt(SM2_SPKI_PREFIX + point, b64(canonical).encode())
    sequence, _ = der_value(der, 0, 0x30)
    x, offset = der_value(sequence, 0, 2)
    y, offset = der_value(sequence, offset, 2)
    digest, offset = der_value(sequence, offset, 4)
    ciphertext, _ = der_value(sequence, offset, 4)
    x = int.from_bytes(x, "big").to_bytes(32, "big")
    y = int.from_bytes(y, "big").to_bytes(32, "big")
    return (b"\x04" + x + y + ciphertext + digest).hex()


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
            raise ValueError(f"{service}: code=-401，请在微信重新授权后更新会话")
        raise ValueError(f"{service}: code={code}，服务端拒绝了请求")
    return result


def query(fields, headers):
    config = call("getEncryptConfig", {}, headers)
    config = config.get("content") or config
    rsa_ciphertext = openssl_encrypt(
        base64.b64decode(RSA_KEY), BILL_PATH.encode(), "-pkeyopt", "rsa_padding_mode:pkcs1"
    )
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
    page_info = content.get("pageInfo") or {}
    total_pages = int(content.get("totalPage") or page_info.get("allPageNum") or 1)
    total_rows = content.get("totalNum")
    if total_rows is None:
        total_rows = page_info.get("allRowNum")
    for page in range(2, total_pages + 1):
        content = query_page({**fields, "pageNo": str(page)}, headers, config, route)
        rows.extend(content.get("arrearInfo") or [])
    bills = [
        {"month": unb64(row["mon"]), "kWh": unb64(row["power"]),
         "CNY": unb64(row["totalMoney"])}
        for row in rows
    ]
    return bills, total_rows, total_pages


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", type=Path, help="mitmproxy capture file on Mac")
    parser.add_argument("--from-month", help="first billing month, YYYYMM")
    parser.add_argument("--to-month", help="last billing month, YYYYMM")
    args = parser.parse_args()
    if args.capture:
        fields, headers = capture_inputs(args.capture)
    else:
        cookie = getpass.getpass("Cookie: ").strip()
        binding = getpass.getpass("bindingNo: ").strip()
        account = getpass.getpass("settleAcctNo（结算户号，明文）: ").strip()
        if not all((cookie, binding, account)):
            raise ValueError("缺少会话或结算户号")
        fields = {
            "payType": "05", "settleAcctNo": account,
            "amtYmFrom": args.from_month or input("起始月份 YYYYMM: ").strip(),
            "amtYmTo": args.to_month or input("结束月份 YYYYMM: ").strip(),
            "pageNo": "1", "pageNum": "10",
        }
        headers = {
            "Cookie": cookie, "bindingNo": binding, "User-Agent": USER_AGENT,
            "Origin": f"https://{HOST}", "Referer": f"https://{HOST}/wechat/",
        }
    fields["amtYmFrom"] = args.from_month or fields["amtYmFrom"]
    fields["amtYmTo"] = args.to_month or fields["amtYmTo"]
    for key in ("amtYmFrom", "amtYmTo"):
        value = fields[key]
        if len(value) != 6 or datetime.strptime(value, "%Y%m").strftime("%Y%m") != value:
            raise ValueError("月份须使用 YYYYMM 格式")
    if fields["amtYmFrom"] > fields["amtYmTo"]:
        raise ValueError("起始月份不能晚于结束月份")
    bills, total_rows, total_pages = query(fields, headers)
    print(json.dumps({"code": 0, "billCount": len(bills), "serverTotal": total_rows,
                      "pagesRead": total_pages, "bills": bills},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, URLError, ValueError, KeyError, ImportError, subprocess.TimeoutExpired) as exc:
        raise SystemExit(f"查询失败：{exc}") from None
