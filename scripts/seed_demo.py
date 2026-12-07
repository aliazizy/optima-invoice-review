"""Save one synthetic invoice to a local API, safely replayable without Gemini."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--api', default='http://127.0.0.1:8000')
    args = parser.parse_args()
    url = urlsplit(args.api)
    if url.scheme != 'http' or url.hostname not in {'localhost', '127.0.0.1', '::1'} or url.username or url.password or url.query or url.fragment:
        parser.error('Use a loopback HTTP API without credentials, query or fragment.')
    payload = (Path(__file__).resolve().parents[1] / 'examples/invoice.json').read_bytes()
    request = Request(args.api.rstrip('/') + '/invoices', data=payload,
        headers={'Content-Type': 'application/json', 'Idempotency-Key': 'optima-portfolio-sample-001'}, method='POST')
    with urlopen(request, timeout=10) as response:
        record = json.load(response)
    print('Synthetic invoice saved/replayed:', record['id'])


if __name__ == '__main__':
    main()
