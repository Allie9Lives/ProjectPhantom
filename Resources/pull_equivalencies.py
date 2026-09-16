"""
Pull course equivalency data directly from the CollegeTransfer.Net
OData backend (courseatlasservices.azurewebsites.net), bypassing the
jQuery-UI widget entirely.

Usage:
    python pull_equivalencies.py --source 998 --target 1006

Where:
    --source = SourceInstitutionId (the school courses transfer FROM)
    --target = TargetInstitutionId (the receiving school, e.g. 1006 = U of Tampa)

Requires: pip install requests
"""

import argparse
import json
import re
import requests

BASE_URL = "https://courseatlasservices.azurewebsites.net/odata/v2/EquivalencySources"
API_KEY = "754dc412-ca84-492f-b597-9e64da4ffcf7"  # University of Tampa widget key

EXPAND = (
    "Equivalency,Equivalency/SourceCourses,Equivalency/TargetCourses,"
    "Equivalency/SourceCourses/UnfilteredCourse,"
    "Equivalency/TargetCourses/UnfilteredCourse"
)

SELECT = (
    "Equivalency/EquivalencyId,"
    "Equivalency/SourceCourses/*,"
    "Equivalency/TargetCourses/*,"
    "Equivalency/SourceCourses/UnfilteredCourse/StartDate,"
    "Equivalency/SourceCourses/UnfilteredCourse/EndDate,"
    "Equivalency/TargetCourses/UnfilteredCourse/StartDate,"
    "Equivalency/TargetCourses/UnfilteredCourse/EndDate"
)


def fetch_equivalencies(source_id: int, target_id: int) -> dict:
    params = {
        "$format": "json",
        "apikey": API_KEY,
        "$expand": EXPAND,
        "$select": SELECT,
        "$orderby": "WildcardRule,Prefix,Number",
        "entity": "EquivalencySources",
        "$filter": (
            f"Equivalency/SourceInstitutionId eq {source_id} "
            f"and Equivalency/TargetInstitutionId eq {target_id}"
        ),
        # deliberately NOT including callback / $callback so we get raw JSON,
        # not JSONP
    }

    resp = requests.get(BASE_URL, params=params, timeout=30)
    resp.raise_for_status()

    text = resp.text.strip()

    # Fallback: if the service JSONP-wraps regardless of missing callback
    # param, strip the wrapper before parsing.
    match = re.match(r"^[A-Za-z0-9_]+\((.*)\);?$", text, re.DOTALL)
    if match:
        text = match.group(1)

    return json.loads(text)


def main():
    parser = argparse.ArgumentParser(description="Pull CollegeTransfer.Net equivalencies")
    parser.add_argument("--source", type=int, required=True, help="Source institution ID")
    parser.add_argument("--target", type=int, required=True, help="Target institution ID")
    parser.add_argument("--out", default="equivalencies.json", help="Output file path")
    args = parser.parse_args()

    data = fetch_equivalencies(args.source, args.target)

    with open(args.out, "w") as f:
        json.dump(data, f, indent=2)

    print(f"Saved response to {args.out}")
    print(json.dumps(data, indent=2)[:2000])  # preview first ~2000 chars


if __name__ == "__main__":
    main()
