"""Authenticated HTTPS client for the isolated relay; no redirects or embedded credentials."""
import base64
import hashlib
import json
import ssl
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPSHandler, HTTPRedirectHandler


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class RelayTransport:
    def __init__(self, url, device, token, context=None):
        parts = urlsplit(url)
        if parts.scheme != 'https' or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
            raise ValueError('Use an HTTPS relay address without credentials in the URL.')
        self.url = url.rstrip('/')
        self.headers = {'X-Relay-Device': device, 'Authorization': 'Bearer ' + token,
                        'Content-Type': 'application/json'}
        self.opener = build_opener(NoRedirect(), HTTPSHandler(context=context or ssl.create_default_context()))

    def _post(self, path, body):
        request = Request(self.url + path, json.dumps(body).encode(), self.headers, method='POST')
        with self.opener.open(request, timeout=15) as response:
            payload = response.read(1024 * 1024 + 1)
        if len(payload) > 1024 * 1024:
            raise ValueError('Relay response exceeds the size limit.')
        result = json.loads(payload)
        if not isinstance(result, dict):
            raise ValueError('Invalid relay response.')
        return result

    def claim(self):
        return self._post('/claim', {})['envelope']

    def enqueue(self, recipient, operation, payload):
        result = self._post('/enqueue', {'recipient': recipient, 'operation': operation,
            'ciphertext': base64.b64encode(payload).decode(), 'digest': hashlib.sha256(payload).hexdigest()})
        if result.get('delivery') not in ('queued', 'delivered'):
            raise ValueError('Relay did not confirm queue delivery.')
        return result['delivery']

    def ack(self, sender, operation, lease):
        if self._post('/ack', {'sender': sender, 'operation': operation, 'lease': lease}).get('delivery') != 'delivered':
            raise ValueError('Relay did not acknowledge delivery.')
