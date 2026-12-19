"""ChiefOfStaff adaptations of two Apache-2.0 sources. See NOTICE.
Modified from HeartBeat 2 heartbeat2/schedule.py (quiet and day helpers only)
and Hermes Project Stewardship objectives/evaluators.py (strict numeric targets
only, added finite checks, length bound, public compare, no commands).
"""
import math
import re
from datetime import datetime, timedelta, tzinfo
from zoneinfo import ZoneInfo

def zone(timezone: str | tzinfo) -> tzinfo:
    # Policy resolves a blank timezone before calling scheduling functions.
    return ZoneInfo(timezone) if isinstance(timezone, str) else timezone


def _hm(value: str) -> tuple[int, int]:
    if not re.fullmatch(r"\d{2}:\d{2}", value):
        raise ValueError("expected HH:MM")
    hour, minute = map(int, value.split(":"))
    if hour > 23 or minute > 59:
        raise ValueError("invalid HH:MM")
    return hour, minute


def _local_instant(naive: datetime, tz: tzinfo, *, later: bool = False) -> float:
    # Round-trip checks distinguish real local times from ZoneInfo's imaginary
    # spring-gap values. No clock reads or I/O are involved.
    for _ in range(24 * 60 + 1):
        candidates = []
        for fold in (0, 1):
            aware = naive.replace(tzinfo=tz, fold=fold)
            stamp = aware.timestamp()
            if datetime.fromtimestamp(stamp, tz).replace(tzinfo=None) == naive:
                candidates.append(stamp)
        if candidates:
            return max(candidates) if later else min(candidates)
        naive += timedelta(minutes=1)
    raise ValueError("no valid local time within one day")


def quiet_end(now: float, quiet_hours: str, timezone: str | tzinfo) -> float | None:
    if not quiet_hours:
        return None
    try:
        start, end = quiet_hours.split("-")
        start_hm, end_hm = _hm(start), _hm(end)
    except (ValueError, AttributeError) as exc:
        raise ValueError("quiet_hours must be HH:MM-HH:MM") from exc
    if start_hm == end_hm:
        return None
    tz = zone(timezone)
    date = datetime.fromtimestamp(now, tz).date()
    for offset in (-1, 0):
        begin_day = date + timedelta(days=offset)
        end_day = begin_day + timedelta(days=int(start_hm > end_hm))
        begin = _local_instant(datetime.combine(begin_day, datetime.min.time()).replace(
            hour=start_hm[0], minute=start_hm[1]), tz)
        finish = _local_instant(datetime.combine(end_day, datetime.min.time()).replace(
            hour=end_hm[0], minute=end_hm[1]), tz, later=True)
        if begin <= now < finish:
            return finish
    return None


def local_day(now: float, timezone: str | tzinfo) -> str:
    return datetime.fromtimestamp(now, zone(timezone)).date().isoformat()


_TARGET_RE = re.compile(r"^(>=|<=|>|<|==|!=)\s*(-?\d+(?:\.\d+)?)$")

def parse_target(target: str):
    if not isinstance(target, str) or len(target) > 48:
        raise ValueError("expected a numeric target")
    m = _TARGET_RE.match(target.strip())
    if not m:
        raise ValueError(
            f"invalid target '{target}'; expected one of >= <= > < == != followed by a number"
        )
    op, num = m.group(1), float(m.group(2))
    return op, num


def compare(measured: float, target: str) -> bool:
    if type(measured) not in (float, int) or not math.isfinite(measured):
        raise ValueError("missing or invalid measurement")
    op, num = parse_target(target)
    return {
        ">=": measured >= num,
        "<=": measured <= num,
        ">": measured > num,
        "<": measured < num,
        "==": measured == num,
        "!=": measured != num,
    }[op]
