#!/usr/bin/env python3
# Author: Silas Cutler (p1nk.io)
# cli_tool.py

import click
import os
import requests
import json
from datetime import datetime, timedelta, timezone
from urllib.parse import quote
from tabulate import tabulate
import textwrap

API_URL = "https://ecrime.ch/api/v1"
API_KEY = os.getenv('ECRIME_API_KEY', None)
API_TIMEOUT = 30


def callAPI(method, url, json=None, params=None):
    if not API_KEY:
        print("[!] ECRIME_API_KEY is not set")
        return False, {}

    headers = {"X-API-Key": API_KEY}
    method = method.upper()
    if method not in {"GET", "POST"}:
        print(f"[!] Unsupported API method: {method}")
        return False, {}

    try:
        if method == "GET":
            res = requests.get(url, headers=headers, params=params, timeout=API_TIMEOUT)
        else:
            res = requests.post(url, headers=headers, json=json, params=params, timeout=API_TIMEOUT)
    except requests.RequestException as e:
        print(f"[!] Error calling API: {e}")
        return False, {}

    try:
        response = res.json()
    except ValueError as e:
        print(f"[!] Error converting response to JSON (HTTP {res.status_code}): {e}")
        return False, {}

    if not isinstance(response, dict):
        print(f"[!] Unexpected API response (HTTP {res.status_code}): expected a JSON object")
        return False, {}

    status = str(response.get("status", ""))
    if res.ok and status == "200":
        return True, response

    message = response.get("message", res.reason)
    if res.status_code == 403 or status == "403":
        print(f"[X] HTTP 403 - your account is unauthorized to make this request: {url}")
    else:
        print(f"[!] API request failed (HTTP {res.status_code}): {message}")
    return False, response



@click.group(invoke_without_command=True)
@click.pass_context
def cli(ctx):
    """A CLI tool to interact with the eCrime.ch."""
    if ctx.invoked_subcommand is None:
        click.echo(ctx.get_help())


@click.command()
def login():
    """Test authentication"""
    success, response = callAPI('GET', f"{API_URL}/login/")
    if success:
        click.echo(f"[+] Login: {response.get('message', 'OK')}")
        return True
    raise click.ClickException(response.get('message', 'API request failed'))


@click.command()
@click.option('--event_id', '--event-id', default=None, help="View specific id.")
@click.option('--search', default=None, help="Search tracked events")
@click.option('--from_timestamp', '--from-timestamp', default=None, help="Start date (YYYY-MM-DD).")
@click.option('--to_timestamp', '--to-timestamp', default=None, help="End date (YYYY-MM-DD).")
@click.option('--updated-since', default=None, help="List events updated since a timestamp (supports ISO-8601, date, or Unix time).")
@click.option('--until', default=None, help="Freeze the incremental-sync upper bound; reuse it for later cursor pages.")
@click.option('--limit', type=click.IntRange(min=1, max=1000), default=None, help="Maximum updated events (1-1000).")
@click.option('--cursor', default=None, help="Continue incremental sync with a returned next_cursor.")
@click.option('--sector', multiple=True, help="Filter event lists by sector; repeat for multiple values.")
@click.option('--actor', multiple=True, help="Filter event lists by actor; repeat for multiple values.")
@click.option('--domain', multiple=True, help="Filter event lists by domain; repeat for multiple values.")
@click.option('--country', multiple=True, help="Filter event lists by country; repeat for multiple values.")
@click.option('--employees', multiple=True, help="Filter event lists by employee range; repeat for multiple values.")
@click.option('--outjson', is_flag=True, default=False, help="Output JSON response.")
def events(event_id, search, from_timestamp, to_timestamp, updated_since, until, limit, cursor, sector, actor, domain, country, employees, outjson):
    """List and search events, including incremental updates."""
    filters = {
        key: list(values) if len(values) > 1 else values[0]
        for key, values in {
            "sector": sector,
            "actor": actor,
            "domain": domain,
            "country": country,
            "employees": employees,
        }.items()
        if values
    }

    if updated_since is not None:
        if event_id is not None or search is not None or filters or from_timestamp is not None or to_timestamp is not None:
            raise click.UsageError("--updated-since cannot be combined with event search, date-range, or filter options")
        if cursor is not None and until is None:
            raise click.UsageError("--cursor requires --until; reuse the sync.until value from the previous page")
        params = {"since": updated_since}
        if until is not None:
            params["until"] = until
        if limit is not None:
            params["limit"] = limit
        if cursor is not None:
            params["cursor"] = cursor
        success, response = callAPI('GET', f"{API_URL}/events/updated/", params=params)
        if not success:
            click.echo("[!] Error - Unable to list updated events")
            raise click.exceptions.Exit(1)
        if outjson:
            click.echo(json.dumps(response))
            return True
        sync = response.get("sync", {})
        click.echo(f"[+] Updated events: {response.get('results', len(response.get('data', [])))}; has_more={sync.get('has_more', False)}; next_cursor={sync.get('next_cursor')}")
        data = response.get("data") or []
        events = [["id", "Leak Site", "Leak Title", "Country", "First Seen", "Last Update"]]
        for event in data:
            events.append([
                event.get("id", "-"),
                event.get("leak_site", "-"),
                event.get("leak_title", "-"),
                event.get("country", "-"),
                event.get("first_seen", "-"),
                event.get("last_update", "-"),
            ])
        click.echo(tabulate(events[1:], headers=events[0], tablefmt='fancy_grid'))
        return True
    elif until is not None or limit is not None or cursor is not None:
        raise click.UsageError("--until, --limit, and --cursor require --updated-since")
    elif event_id is not None and (search is not None or filters):
        raise click.UsageError("--event-id cannot be combined with search or list filters")
    elif search is not None and filters:
        raise click.UsageError("--search cannot be combined with list filters")

    time_params = "from/{}/to/{}/"

    # Errors when timestamp set
    if from_timestamp is None:
        from_timestamp = (datetime.now(timezone.utc) - timedelta(days=30)).strftime("%Y-%m-%d")
    if to_timestamp is None:
        to_timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    time_params = time_params.format(quote(from_timestamp, safe=''), quote(to_timestamp, safe=''))

    if event_id is not None:
        success, response = callAPI('GET', f"{API_URL}/events/view/{quote(str(event_id), safe='')}/")

        if success:

            if outjson:
                click.echo(json.dumps(response.get('data')))
                return True

            data = response.get('data') or []
            if not data:
                click.echo(f"[!] No events found for ID: {event_id}")
                return True

            rec = data[0]
            event = []
            ignore_keys = ['extra', 'logo', 'status']
            for _k in rec.keys():
                if _k in ignore_keys:
                    continue
                val = '\n'.join(textwrap.wrap(str(rec.get(_k)), 110))
                event.append([_k, val])

            click.echo(tabulate(event, tablefmt='fancy_grid'))
            return True
        else:
            click.echo(f"[!] Error searching for event ID: {event_id}")
            raise click.exceptions.Exit(1)

  
    elif search is None:
        endpoint = f"{API_URL}/events/list/{time_params}"
        if filters:
            success, response = callAPI('POST', endpoint, json=filters)
        else:
            success, response = callAPI('GET', endpoint)
    else:
        encoded_search = quote(search, safe="")
        success, response = callAPI('GET', f"{API_URL}/events/search/{encoded_search}/{time_params}")

    if success:
        if outjson:
            click.echo(json.dumps(response.get('data')))
            return True

        events = [[ "id", "Leak Site", "Leak Title", "Country", "First Seen"]]
        for _event in response.get('data') or []:
            # print(_event)
            events.append([
                _event.get("id", "-"),
                _event.get("leak_site", "-"),
                _event.get("leak_title", "-"),
                _event.get("country", "-"),
                # _event.get("name", "-"),
                _event.get("first_seen", "-"),
               
            ]) 
        click.echo(tabulate(events[1:], headers=events[0], tablefmt='fancy_grid'))
    else:
        click.echo("[!] Error - Unable to list/search events")
        raise click.exceptions.Exit(1)



@click.command()
@click.option('--search', default=None, help="Search leaksites")
@click.option('--online', is_flag=True, default=False, help="Show online leaksites.")
@click.option('--outjson', is_flag=True, default=False, help="Output JSON response.")
def leaksites(search, online, outjson):
    """Leaksites - Search / Online"""


    if online:
        success, response = callAPI('GET', f"{API_URL}/leaksites/list/online/")
    elif search is None:
        success, response = callAPI('GET', f"{API_URL}/leaksites/list/")
    else:
        success, response = callAPI('GET', f"{API_URL}/leaksites/search/{quote(search, safe='')}/")


    if success:
        if outjson:
            click.echo(json.dumps(response.get('data')))
            return

        # Check status
        leaksite = [[ "id", "Leak Site", "Last Seen", "URL"]]
        for _site in response.get('data') or []:
            # print(_site)
            leaksite.append([
                _site.get("id", "-"),
                _site.get("leaksite_name", "-"),
                _site.get("last_seen", "-"),
                _site.get("url", "-"),
                
            ])
        click.echo(tabulate(leaksite[1:], headers=leaksite[0], tablefmt='fancy_grid'))
    else:
        click.echo("[!] Error - Unable to list/search leaksites")
        raise click.exceptions.Exit(1)

@click.command()
@click.option('--actor_id', default=None, help="View Actor by ID")
@click.option('--search', default=None, help="Search actor profiles")
@click.option('--outjson', is_flag=True, default=False, help="Output JSON response.")
def actors(actor_id, search, outjson):
    """Actors - Search / Online"""

    # If Actor_ID - Pull /actors/view/:ID
    if actor_id is not None:
        success, response = callAPI('GET', f"{API_URL}/actors/view/{quote(str(actor_id), safe='')}/")

        if success:
            if outjson:
                click.echo(json.dumps(response.get('data')))
                return True

            data = response.get('data') or []
            if not data:
                click.echo(f"[!] No actors found with ID: {actor_id}")
                return True

            rec = data[0]
            actor = []
            ignore_keys = ['screenshot_image']

            for _k in rec.keys():
                if _k in ignore_keys:
                    continue
                val = '\n'.join(textwrap.wrap(str(rec.get(_k)), 110))
                actor.append([_k, val])
            click.echo(tabulate(actor, tablefmt='fancy_grid'))
            return True
        else:
            click.echo(f"[!] Error searching for ID: {actor_id}")
            raise click.exceptions.Exit(1)
  


    elif search is not None:
        success, response = callAPI('GET', f"{API_URL}/actors/search/{quote(search, safe='')}/")

    else:
        success, response = callAPI('GET', f"{API_URL}/actors/list/")


    if success:
        # Handle JSON output and return
        if outjson:
            click.echo(json.dumps(response.get('data')))
            return True
            
        actors = [[ "id", "Name", "Alt Names"]]

        for _actor in response.get('data') or []:
            alt_names = ""
            if isinstance(_actor.get("name_alt"), str):
                alt_names = _actor.get("name_alt")
            elif isinstance(_actor.get("name_alt", []), list):
                alt_names = ",".join(_actor.get("name_alt", []))

            actors.append([
                _actor.get("id", "-"),
                _actor.get("name", "-"),
                alt_names,
                
            ])
        click.echo(tabulate(actors[1:], headers=actors[0], tablefmt='fancy_grid',))
    else:
        click.echo("[!] Error - Unable to list/search actors")
        raise click.exceptions.Exit(1)




cli.add_command(login)
cli.add_command(events)
cli.add_command(leaksites)
cli.add_command(actors)


if __name__ == "__main__":
    if API_KEY is None:
        print("[!] `ECRIME_API_KEY` environmental variable missing.  Please set key and try again")
    else:
        cli()