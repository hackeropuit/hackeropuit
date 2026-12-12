#!/usr/bin/python3

import glob
from pathlib import Path
from datetime import datetime, date, timedelta, timezone

from ruamel.yaml import YAML
import simplejson as json
from icalendar import Calendar, Event


def parse_date(value):
    """Convert a YAML date, datetime or ISO date string into a date."""
    if isinstance(value, datetime):
        return value.date()

    if isinstance(value, date):
        return value

    if isinstance(value, str):
        try:
            return date.fromisoformat(value.strip())
        except ValueError:
            return None

    return None


def load_events():
    """Load events from all YAML files and validate their structure."""
    yaml = YAML(typ="safe", pure=True)
    all_events = []

    for filename in glob.glob("events/*.yaml"):
        try:
            with open(filename, "r", encoding="utf-8") as stream:
                loaded = yaml.load(stream)

            if loaded is None:
                print(f"Warning: Empty YAML file: {filename}")
                continue

            if isinstance(loaded, dict):
                loaded = [loaded]

            if not isinstance(loaded, list):
                print(f"Warning: Unexpected YAML structure in {filename}")
                continue

            for index, event in enumerate(loaded):
                if not isinstance(event, dict):
                    print(
                        f"Warning: Invalid event in {filename}, "
                        f"entry {index + 1}: expected a dictionary"
                    )
                    continue

                event_name = event.get("Name", "Unnamed event")

                # Check required fields
                if not event.get("Name"):
                    print(f"Warning: Missing Name in {filename}, entry {index + 1}")
                    continue

                start_date = parse_date(event.get("StartDate"))
                end_date = parse_date(event.get("EndDate"))

                if start_date is None:
                    print(f"Warning: Invalid or missing StartDate for {event_name}")
                    continue

                if end_date is None:
                    print(f"Warning: Invalid or missing EndDate for {event_name}")
                    continue

                if end_date < start_date:
                    print(f"Warning: EndDate before StartDate for {event_name}")
                    continue

                # Normalize dates and optional fields
                validated_event = {
                    "Name": str(event["Name"]),
                    "Location": str(event.get("Location") or ""),
                    "StartDate": start_date,
                    "EndDate": end_date,
                    "Comment": str(event.get("Comment") or ""),
                    "URL": str(event.get("URL") or ""),
                }

                all_events.append(validated_event)

        except OSError as exc:
            print(f"Error reading {filename}: {exc}")

        except Exception as exc:
            print(f"Unexpected error processing {filename}: {exc}")

    return all_events


# Main processing
today = date.today()

all_events = load_events()

# Filter events for JSON output.
# Events ending today are still included.
okevents = [
    event for event in all_events
    if event["EndDate"] >= today
]

# Sort events by start date
okevents.sort(key=lambda event: event["StartDate"])

# Generate JSON
json_output = {
    "last_updated": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    "events": okevents
}

try:
    with open("events.json", "w", encoding="utf-8") as output:
        json.dump(
            json_output,
            output,
            indent=4,
            default=str,
            ensure_ascii=False
        )

    print(f"Generated events.json with {len(okevents)} events.")

except OSError as exc:
    print(f"Error writing events.json: {exc}")


# Generate iCalendar
cal = Calendar()
cal.add("prodid", "-//Hack er op uit//hackeropuit.nl//")
cal.add("version", "2.0")

# Use one timestamp for all calendar entries
now = datetime.now(timezone.utc)

for source_event in all_events:
    event = Event()

    event.add("transp", "TRANSPARENT")
    event.add("dtstamp", now)

    # Use an event-specific UID
    event.add(
        "uid",
        f"{source_event['Name']}/{source_event['StartDate']}"
        "@hackeropuit.nl"
    )

    event.add("summary", source_event["Name"])
    event.add("dtstart", source_event["StartDate"])

    # iCalendar DTEND is exclusive.
    # Our YAML EndDate is inclusive, so add one day.
    event.add(
        "dtend",
        source_event["EndDate"] + timedelta(days=1)
    )

    if source_event["Location"]:
        event.add("location", source_event["Location"])

    if source_event["Comment"]:
        event.add("description", source_event["Comment"])

    if source_event["URL"]:
        event.add("url", source_event["URL"])

    cal.add_component(event)

try:
    with open("events.ics", "wb") as output:
        output.write(cal.to_ical())

    print(f"Generated events.ics with {len(all_events)} events.")

except OSError as exc:
    print(f"Error writing events.ics: {exc}")


print("Event update completed.")

