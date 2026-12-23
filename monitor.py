"""USTB dorm power reminder. No third-party Python packages are required."""

import argparse
import json
import os
import re
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path


METER_URL = "http://fspapp.ustb.edu.cn/app.GouDian/index.jsp?m=alipay&c=AliPay&a=getDbYe"
PUSH_BASE = "https://sctapi.ftqq.com/"
BEIJING = timezone(timedelta(hours=8))
STATE_FILE = Path(".runtime/state.json")
THRESHOLD = Decimal("10")
DAILY_LIMIT = 4
MAX_BYTES = 1024 * 1024


class ReminderError(Exception):
    """Only fixed, user-safe messages may be shown in Actions logs."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def post(url, fields, error):
    """Never log the URL, request, response or underlying exception."""
    try:
        request = urllib.request.Request(
            url,
            data=urllib.parse.urlencode(fields).encode("ascii"),
            headers={"Accept": "application/json",
                     "Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=25) as response:
            data = response.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError
        result = json.loads(data.decode("utf-8"), parse_float=Decimal)
        if not isinstance(result, dict):
            raise ValueError
        return result
    except Exception:
        # HTTP errors can embed the full SendKey in a URL.
        raise ReminderError(error) from None


def meter_number():
    number = os.getenv("USTB_AMMETER_NUMBER", "").strip()
    if not re.fullmatch(r"[0-9]{1,10}", number) or not 0 < int(number) <= 4294967295:
        raise ReminderError("请检查 Secret USTB_AMMETER_NUMBER，填写本人宿舍的数字电表号。")
    return number


def send_key():
    key = os.getenv("SERVERCHAN_SENDKEY", "").strip()
    if not re.fullmatch(r"SCT[A-Za-z0-9]+", key):
        raise ReminderError("请检查 Secret SERVERCHAN_SENDKEY，需要 Server酱 Turbo 的 SCT 密钥。")
    return key


def query(number):
    data = post(METER_URL, {"DBNum": number}, "学校查询失败，请稍后再试。")
    if data.get("statusCode") != "200":
        raise ReminderError("学校未确认查询成功，请核对电表号和查询时段。")
    raw = data.get("ServiceKey")
    message = "学校未返回有效的剩余电量，本次不按零度处理。"
    if isinstance(raw, bool) or not isinstance(raw, (int, str, float, Decimal)):
        raise ReminderError(message)
    try:
        value = Decimal(str(raw).strip())
    except (InvalidOperation, ValueError):
        raise ReminderError(message) from None
    if not value.is_finite() or value < 0 or len(str(value)) > 32:
        raise ReminderError(message)
    return value


def notify(title, body):
    error = "微信推送失败，请核对 SendKey、默认通道和当日额度。"
    result = post(PUSH_BASE + send_key() + ".send", {"title": title, "desp": body}, error)
    if type(result.get("code")) is not int or result["code"] != 0:
        raise ReminderError(error)


@dataclass
class State:
    # This allowlist is all that may go into the shared Actions cache.
    low_sent: bool = False
    failures: int = 0
    failure_sent: bool = False
    day: str = ""
    sent: int = 0

    @classmethod
    def load(cls, path):
        if not path.exists():
            return cls()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            state = cls(**data)
            if (type(state.low_sent) is not bool or type(state.failure_sent) is not bool
                    or type(state.failures) is not int or not 0 <= state.failures <= 3
                    or type(state.sent) is not int or not 0 <= state.sent <= DAILY_LIMIT
                    or type(state.day) is not str
                    or (state.day and date.fromisoformat(state.day).isoformat() != state.day)):
                raise ValueError
            return state
        except (ValueError, OSError, TypeError):
            raise ReminderError("提醒状态无效，请先运行 reset-state，再运行 check。") from None

    def save(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(self), sort_keys=True), encoding="utf-8")
        tmp.replace(path)
        if os.getenv("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
                output.write("changed=true\n")

    def alert(self, today, title, body):
        if self.day != today:
            self.day, self.sent = today, 0
        if self.sent >= DAILY_LIMIT:
            raise ReminderError("已达到当天的自动提醒上限，下次检查会重新判断。")
        notify(title, body)
        self.sent += 1


def check(number, state, today):
    try:
        remaining = query(number)
    except ReminderError:
        state.failures = min(3, state.failures + 1)
        if state.failures >= 3 and not state.failure_sent:
            state.alert(today, "宿舍电量连续查询失败", "连续三次未能查询，请在学校页面核对电量。")
            state.failure_sent = True
        raise

    state.failures, state.failure_sent = 0, False
    if remaining >= THRESHOLD:
        state.low_sent = False
    elif not state.low_sent:
        state.alert(today, f"宿舍电量不足，剩余 {remaining} 度", "请及时在学校官方渠道核对并充值。")
        state.low_sent = True
    print("正式检查完成。为保护隐私，日志不显示读数或提醒结果。")


def within_hours(now):
    return 20 <= now.hour * 60 + now.minute < 23 * 60 + 20


def run(mode, now, path):
    if mode == "test-wechat":
        notify("宿舍电量提醒测试", "收到这条消息，说明推送通道已接通。本次没有查询电表。")
        print("推送服务已接受测试消息，请在微信确认收到。")
        return
    if mode == "reset-state":
        State().save(path)
        print("已重置本项目的提醒标记和计数，下次检查会重新判断。")
        return
    if not within_hours(now):
        if mode == "check":
            print("当前不在查询时段，本次跳过。")
            return
        raise ReminderError("请在北京时间 00:20 至 23:20 之间核对电量。")

    number = meter_number()
    if mode == "query-only":
        query(number)
        print("查询成功。未发送微信，日志不显示读数。")
        return
    send_key()
    if mode == "verify":
        remaining = query(number)
        notify(f"电表核对，剩余 {remaining} 度", "请与学校平台自己宿舍的剩余度数核对。")
        print("核对消息已提交，请在微信查看读数并与学校页面比对。")
        return
    if mode != "check":
        raise ReminderError("未知模式。")
    state = State.load(path)
    before = asdict(state)
    try:
        check(number, state, now.date().isoformat())
    finally:
        # A failed query must still be counted for the next run.
        if asdict(state) != before:
            state.save(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["query-only", "test-wechat", "verify", "check", "reset-state"])
    args = parser.parse_args()
    try:
        run(args.mode, datetime.now(BEIJING), STATE_FILE)
    except ReminderError as exc:
        print(f"操作未完成。{exc}")
        return 1
    except Exception:
        print("操作未完成。请检查运行环境和状态文件，切勿公开密钥或原始响应。")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
