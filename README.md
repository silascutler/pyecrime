# eCrime.ch Client

`pyecrime` is a command-line client for the [eCrime.ch API](https://ecrime.ch/api/docs/).

## Installation

Requires Python 3.10 or newer.

```sh
python -m pip install pyecrime
```

To install from a checkout:

```sh
git clone https://github.com/silascutler/pyecrime.git
cd pyecrime
python -m pip install .
```

## Authentication

Set your API key in `ECRIME_API_KEY`. The key is read from the environment and sent in the `X-API-Key` request header.

```sh
export ECRIME_API_KEY="your-api-key"
ecrime login
```

## Examples

List recent events as JSON:

```sh
ecrime events --outjson
```

Filter events by more than one field; list filters may be repeated:

```sh
ecrime events --sector Healthcare --country Canada
```

Fetch updates incrementally:

```sh
SINCE="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
ecrime events --updated-since "$SINCE" --limit 500 --outjson
```

The response contains a `sync` object with the frozen upper bound (`until`), `has_more`, and `next_cursor`. For the next page, retain the exact same `--updated-since` and `--until`, and pass the returned `--cursor`; optionally retain the same `--limit`:

```sh
# Set these to the values returned by the first response's sync object.
UNTIL="<sync.until>"
NEXT_CURSOR="<sync.next_cursor>"
ecrime events --updated-since "$SINCE" --until "$UNTIL" \\
  --cursor "$NEXT_CURSOR" --limit 500 --outjson
```

Only request another page when `sync.has_more` is true. Set `SINCE` to the exact timestamp used for the first request.

Use `ecrime --help` and `ecrime events --help` to see all commands and options.

## API contract

- API documentation: <https://ecrime.ch/api/docs/>
- OpenAPI contract: <https://ecrime.ch/help/api/openapi.yaml>

## License

Apache-2.0. See [LICENSE](LICENSE).
