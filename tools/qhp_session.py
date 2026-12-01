#!/usr/bin/env python3
"""Extract a QHP session from a local mitmproxy capture."""
import argparse
import base64
import json
import os
from http.cookies import SimpleCookie
from pathlib import Path

from mitmproxy import http, io
from mitmproxy.exceptions import FlowReadException


def extract(path):
    latest = None
    latest_time = float("-inf")
    with path.open("rb") as source:
        for flow in io.FlowReader(source).stream():
            if not isinstance(flow, http.HTTPFlow) or flow.response is None:
                continue
            req = flow.request
            if (req.pretty_host, req.method, req.path, req.headers.get("hyServiceName")) != (
                "qhp.qianhaipower.com", "POST", "/wechatWeb/wx/serviceInvoke", "rcvblList"
            ):
                continue
            cookie = req.headers.get("Cookie", "")
            binding = req.headers.get("bindingNo", "").strip()
            try:
                parsed = SimpleCookie(cookie)
                if not binding or not all(parsed.get(name) and parsed[name].value
                                          for name in ("JSESSIONID", "openId")):
                    continue
                result = json.loads(flow.response.get_text())
                if result.get("code") != 0:
                    continue
            except (ValueError, AttributeError):
                continue
            timestamp = req.timestamp_start or 0
            if timestamp < latest_time:
                continue
            latest = {"cookie": cookie, "bindingNo": binding}
            latest_time = timestamp
            try:
                body = json.loads(req.get_text())
                latest["settleAcctNo"] = base64.b64decode(
                    body["settleAcctNo"], validate=True
                ).decode()
            except (ValueError, KeyError, TypeError):
                pass
    if latest is None:
        raise ValueError("抓包中没有找到带完整会话的成功账单请求。请用微信打开月度账单后重新抓包。")
    return latest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path, help="mitmproxy .flows file")
    parser.add_argument("output", type=Path, help="new private JSON file")
    args = parser.parse_args()
    try:
        session = extract(args.capture)
        fd = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as target:
            json.dump(session, target, ensure_ascii=False, indent=2)
            target.write("\n")
    except FileExistsError:
        parser.exit(1, "输出文件已存在，请换一个文件名。\n")
    except (OSError, ValueError, FlowReadException):
        parser.exit(1, "提取失败。请检查文件路径，确认抓包中有成功的 rcvblList 请求，并选择可写的输出目录。\n")
    print(f"已保存会话：{args.output}")


if __name__ == "__main__":
    main()
