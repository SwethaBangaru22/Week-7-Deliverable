"""Date / phone normalisation tests (pure Python, fast)."""

from __future__ import annotations

from datetime import date

import pytest

from app.normalize import DateRange, find_date_ranges, normalize_phone, parse_month_year, total_years

TODAY = date(2026, 11, 15)


# ------------------------------------------------------------------ parse_month_year


@pytest.mark.parametrize(
    ("raw", "start", "end"),
    [
        ("Jan 2020", "2020-01", "2020-01"),
        ("January 2020", "2020-01", "2020-01"),
        ("jan 2020", "2020-01", "2020-01"),
        ("Sept. 2019", "2019-09", "2019-09"),
        ("Sep 2019", "2019-09", "2019-09"),
        ("September, 2019", "2019-09", "2019-09"),
        ("Dec. 2021", "2021-12", "2021-12"),
        ("May 2018", "2018-05", "2018-05"),
        ("Jan-2020", "2020-01", "2020-01"),
        ("15 Jan 2020", "2020-01", "2020-01"),
        ("Jan 15, 2020", "2020-01", "2020-01"),
        ("01/2020", "2020-01", "2020-01"),
        ("1/2020", "2020-01", "2020-01"),
        ("12/2020", "2020-12", "2020-12"),
        ("01-2020", "2020-01", "2020-01"),
        ("01.2020", "2020-01", "2020-01"),
        ("01/15/2020", "2020-01", "2020-01"),
        ("2020-01", "2020-01", "2020-01"),
        ("2020/01", "2020-01", "2020-01"),
        ("2020-1", "2020-01", "2020-01"),
        ("2020-01-15", "2020-01", "2020-01"),
        ("2020", "2020-01", "2020-12"),
        ("Summer 2017", "2017-06", "2017-06"),
        ("Fall 2019", "2019-09", "2019-09"),
        ("Autumn 2019", "2019-09", "2019-09"),
        ("Spring 2020", "2020-03", "2020-03"),
        ("Winter 2018", "2018-12", "2018-12"),
        ("'19", "2019-01", "2019-12"),
        ("’19", "2019-01", "2019-12"),
        ("Jan '19", "2019-01", "2019-01"),
        ("Jan’19", "2019-01", "2019-01"),
        ("Summer '17", "2017-06", "2017-06"),
        ("'98", "1998-01", "1998-12"),
        ("  (Jan 2020)  ", "2020-01", "2020-01"),
    ],
)
def test_parse_month_year(raw: str, start: str, end: str):
    assert parse_month_year(raw) == start
    assert parse_month_year(raw, "start") == start
    assert parse_month_year(raw, "end") == end


@pytest.mark.parametrize(
    "raw",
    ["", "Present", "Current", "Jan", "Foo 2020", "13/2020", "2020-13", "1820", "123", "Jan 20", "2020s"],
)
def test_parse_month_year_rejects(raw: str):
    assert parse_month_year(raw) is None


# ------------------------------------------------------------------ find_date_ranges


def one(text: str) -> DateRange:
    ranges = find_date_ranges(text)
    assert len(ranges) == 1, ranges
    return ranges[0]


@pytest.mark.parametrize(
    ("text", "start", "end"),
    [
        ("Jan 2018 - Dec 2021", "2018-01", "2021-12"),
        ("Jan 2018 – Dec 2021", "2018-01", "2021-12"),
        ("Jan 2018 — Dec 2021", "2018-01", "2021-12"),
        ("Jan 2018 to Dec 2021", "2018-01", "2021-12"),
        ("Jan 2018 until Dec 2021", "2018-01", "2021-12"),
        ("Jan 2018 through Dec 2021", "2018-01", "2021-12"),
        ("January 2018-December 2021", "2018-01", "2021-12"),
        ("2015 - 2017", "2015-01", "2017-12"),
        ("2015–2017", "2015-01", "2017-12"),
        ("06/2014 - 08/2015", "2014-06", "2015-08"),
        ("6/2014 to 8/2015", "2014-06", "2015-08"),
        ("2014-06 - 2015-08", "2014-06", "2015-08"),
        ("2019 - Mar 2021", "2019-01", "2021-03"),
        ("Mar 2019 - 2021", "2019-03", "2021-12"),
        ("Summer 2013 - Fall 2013", "2013-06", "2013-09"),
        ("'05 - '07", "2005-01", "2007-12"),
        ("Sept. 2019 – Jan '21", "2019-09", "2021-01"),
        ("Jun – Aug 2012", "2012-06", "2012-08"),
        ("Nov - Feb 2004", "2003-11", "2004-02"),
    ],
)
def test_closed_ranges(text: str, start: str, end: str):
    r = one(text)
    assert (r.start, r.end, r.is_current) == (start, end, False)
    assert text[r.span[0]:r.span[1]] == text.strip()


@pytest.mark.parametrize(
    "text",
    [
        "Jan 2020 - Present", "Jan 2020 – present", "Jan 2020 - PRESENT", "Jan 2020 - Current",
        "Jan 2020 – Currently", "Jan 2020 - Now", "Jan 2020 - Today", "Jan 2020 - Ongoing",
        "Jan 2020 - Till date", "Jan 2020 till date", "Jan 2020 to date", "Jan 2020 to present",
        "01/2020 - Present", "2020 – Present", "Jan 2020 onwards",
    ],
)
def test_open_ranges(text: str):
    r = one(text)
    assert r.start in ("2020-01",)
    assert r.end is None and r.is_current is True


def test_ranges_in_order_with_spans():
    text = (
        "Acme Corp | Software Engineer | Jan 2018 - Dec 2021\n"
        "Beta Inc | Staff Engineer | Jun 2021 – Present\n"
        "Gamma | Intern | Summer 2017\n"
    )
    ranges = find_date_ranges(text)
    assert [(r.start, r.end, r.is_current) for r in ranges] == [
        ("2018-01", "2021-12", False),
        ("2021-06", None, True),
    ]
    assert text[ranges[0].span[0]:ranges[0].span[1]] == "Jan 2018 - Dec 2021"
    assert text[ranges[1].span[0]:ranges[1].span[1]] == "Jun 2021 – Present"
    assert ranges[0].span[0] < ranges[1].span[0]


@pytest.mark.parametrize(
    "text",
    [
        "Phone: +1 (415) 555-2019",
        "call 415-555-2010-2020",
        "+44 2019-2020",
        "id 12019-2020",
        "2019-2020-1234",
        "In 2019 I led a team of 8 engineers.",
        "Graduated May 2020",
        "Grew revenue between 2018 and 2020",
        "Handled 2000-3000 requests per second",
        "Released 2020-12",
        "",
    ],
)
def test_ignores_non_ranges(text: str):
    assert find_date_ranges(text) == []


def test_range_end_before_start_is_still_reported():
    # find_date_ranges reports what is written; total_years drops the nonsense.
    r = one("Dec 2021 - Jan 2020")
    assert (r.start, r.end) == ("2021-12", "2020-01")
    assert total_years([(r.start, r.end)], TODAY) is None


# ------------------------------------------------------------------ total_years


def test_total_years_example_from_spec():
    assert total_years([("2018-01", "2021-12"), ("2021-06", None)], TODAY) == 8.9  # 107 months


def test_single_month_counts_inclusively():
    assert total_years([("2020-01", "2020-01")], TODAY) == round(1 / 12, 1)
    assert total_years([("2020-01", "2020-12")], TODAY) == 1.0


def test_overlap_is_merged_not_double_counted():
    assert total_years([("2019-01", "2020-12"), ("2020-01", "2021-12")], TODAY) == 3.0
    # fully contained
    assert total_years([("2015-01", "2020-12"), ("2016-01", "2016-06")], TODAY) == 6.0


def test_adjacent_ranges_merge_and_gaps_are_excluded():
    assert total_years([("2018-01", "2018-12"), ("2019-01", "2019-12")], TODAY) == 2.0
    assert total_years([("2010-01", "2010-12"), ("2015-01", "2015-12")], TODAY) == 2.0


def test_unsorted_input():
    assert total_years([("2021-01", "2021-12"), ("2018-01", "2018-12")], TODAY) == 2.0


def test_present_and_future_clamped_to_today():
    assert total_years([("2025-12", None)], TODAY) == 1.0  # Dec 2025 .. Nov 2026 = 12 months
    assert total_years([("2025-12", "2030-06")], TODAY) == 1.0


def test_invalid_ranges_skipped():
    assert total_years([("2027-01", None)], TODAY) is None  # starts after today
    assert total_years([("2021-12", "2020-01")], TODAY) is None  # ends before start
    assert total_years([("garbage", None), ("2020-13", "2021-01")], TODAY) is None
    assert total_years([], TODAY) is None
    assert total_years([("2020-01", "2020-12"), ("2030-01", None), ("2022-05", "2021-01")], TODAY) == 1.0


def test_accepts_loose_inputs():
    # year-only and "yyyy-m" strings are tolerated
    assert total_years([("2019", "2020")], TODAY) == 2.0
    assert total_years([("2020-1", "2020-12")], TODAY) == 1.0


def test_ranges_feed_total_years():
    text = "Acme Jan 2018 - Dec 2021; Beta Jun 2021 – Present"
    pairs = [(r.start, r.end) for r in find_date_ranges(text)]
    assert total_years(pairs, TODAY) == 8.9


# ------------------------------------------------------------------ normalize_phone


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("  +1 (415)  555-0100 ", "+1 (415) 555-0100"),
        ("+44 20 7946 0958", "+44 20 7946 0958"),
        ("415.555.0100", "415.555.0100"),
        ("(415)\n555-0100", "(415) 555-0100"),
        ("\t+91 98765\t43210 ", "+91 98765 43210"),
        ("+1 415 555 0100 |", "+1 415 555 0100"),
        ("", ""),
    ],
)
def test_normalize_phone(raw: str, expected: str):
    assert normalize_phone(raw) == expected
