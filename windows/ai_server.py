"""The owner's own AI server (owner-approved 2026-12-04): Ollama on another computer in their Tailscale network,
or on this PC, used for the AI guide instead of a model downloaded by KharchaBook.

Rules:
  * Private only. The address must point at this PC, the home/office network (10.x, 172.16-31.x, 192.168.x) or the
    owner's Tailscale network (100.64.0.0/10, fd7a:115c:a1e0::/48). A name (such as a Tailscale MagicDNS name) is
    looked up and EVERY address it gives must be private. Checked again before every answer, never only once.
    No proxy, no redirects: a server cannot send KharchaBook on to somewhere else.
  * What leaves this PC: the question the owner typed and the built-in help note for it. Never entries, amounts,
    names or the database. The same guards as the downloaded model apply (figures removed, other script or a
    looping answer replaced by the built-in guide, nothing in the books is ever changed).
  * Used only after a test passes (it answers, and fast enough). A server that is off or unreachable gives one
    plain message and the built-in guide; nothing waits for minutes.
Works with Ollama and any other server that speaks the OpenAI chat API (/v1/models, /v1/chat/completions).
"""
import ipaddress, json, socket, time, urllib.error, urllib.parse, urllib.request

DEFAULT_PORT = 11434                      # Ollama's own port
REACH_TIMEOUT = 5                         # a PC that is off or a Tailscale peer that is offline: answer within seconds
READ_TIMEOUT = 180                        # loading a 7B model into memory on the server can take a while
SPEED_PROMPT = 'Write one short sentence about keeping expense receipts.'
ALLOWED_NETS = [ipaddress.ip_network(n) for n in (
    '127.0.0.0/8', '10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16',   # this PC, home or office network
    '100.64.0.0/10',                                                   # Tailscale (CGNAT range)
    '::1/128', 'fc00::/7')]                                            # IPv6 loopback and private (Tailscale fd7a:115c:a1e0::/48)


class ServerError(Exception):
    """A plain message for the owner."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None                        # a 3xx becomes an error instead of a hop to another address


OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())


def normalize(url):
    """'usamatajbaloch', '100.1.2.3:11434', 'http://host:11434/v1/' -> 'http://host:11434'. Raises ServerError."""
    raw = str(url or '').strip()
    if not raw:
        raise ServerError('Type the address of your AI server, for example mypc:11434 or 100.101.102.103:11434.')
    if len(raw) > 200:
        raise ServerError('That address is too long.')
    if '://' not in raw:
        raw = 'http://' + raw
    try:
        u = urllib.parse.urlsplit(raw)
        port = u.port
    except ValueError:
        raise ServerError('That address is not valid. Use a form like mypc:11434.') from None
    if u.scheme not in ('http', 'https'):
        raise ServerError('The address must start with http:// or https://.')
    if u.username or u.password or u.query or u.fragment or not u.hostname:
        raise ServerError('That address is not valid. Use a form like mypc:11434.')
    if u.path.rstrip('/') not in ('', '/v1'):
        raise ServerError('Use only the server’s address and port, for example mypc:11434.')
    host = u.hostname
    port = port or (DEFAULT_PORT if u.scheme == 'http' else 443)
    shown = f'[{host}]' if ':' in host else host
    return f'{u.scheme}://{shown}:{port}'


def _host_port(base):
    u = urllib.parse.urlsplit(base)
    return u.hostname, u.port


def allowed_ip(ip):
    a = ipaddress.ip_address(ip)
    if getattr(a, 'ipv4_mapped', None):
        a = a.ipv4_mapped
    return any(a in n for n in ALLOWED_NETS if n.version == a.version)


def check_private(base, resolve=socket.getaddrinfo):
    """Every address the server's name gives must be on this PC, the private network or Tailscale."""
    host, port = _host_port(base)
    try:
        ips = {i[4][0].split('%')[0] for i in resolve(host, port, proto=socket.IPPROTO_TCP)}
    except (OSError, UnicodeError):
        raise ServerError(f'“{host}” could not be found. Check the name, and that Tailscale is connected on this PC.') from None
    if not ips:
        raise ServerError(f'“{host}” could not be found.')
    bad = sorted(ip for ip in ips if not allowed_ip(ip))
    if bad:
        where = host if host == bad[0] else f'{host} ({bad[0]})'
        raise ServerError(f'{where} is on the internet. Diwan-e-Hisaab uses only a server on this PC, '
                          'your own network or your Tailscale network, so your questions never leave your devices.')
    return sorted(ips)


def reach(base, timeout=REACH_TIMEOUT):
    """Quick check that something is listening, so an offline PC gives a message in seconds, not minutes."""
    host, port = _host_port(base)
    try:
        socket.create_connection((host, port), timeout=timeout).close()
    except OSError:
        raise ServerError(f'The AI server at {host} did not answer. Is that computer on, with Ollama running '
                          'and Tailscale connected on both computers?') from None


def ready(url):
    """normalize + private check + reachable. Returns the base address. Raises ServerError."""
    base = normalize(url)
    check_private(base)
    reach(base)
    return base


def _open(req, timeout):
    try:
        return OPENER.open(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        if 300 <= e.code < 400:
            raise ServerError('The AI server tried to send Diwan-e-Hisaab to another address. Use the server’s own address.') from None
        raise ServerError(f'The AI server refused the request (error {e.code}).') from None
    except (urllib.error.URLError, OSError) as e:
        raise ServerError(f'The AI server could not be reached ({getattr(e, "reason", e)}).') from None


def list_models(base, timeout=10):
    """Model names the server offers (OpenAI /v1/models; Ollama lists the models it has pulled)."""
    with _open(urllib.request.Request(base + '/v1/models'), timeout) as r:
        try:
            d = json.loads(r.read(1 << 20))
            names = sorted({str(m['id']) for m in d.get('data') or [] if m.get('id')})
        except (ValueError, KeyError, TypeError, AttributeError):
            raise ServerError('This does not look like an Ollama server. Check the address and port (Ollama uses 11434).') from None
    return names


def stream_chat(base, messages, stop, on_text, max_tokens=220, model=None, timeout=READ_TIMEOUT):
    """OpenAI-style streaming chat; calls on_text(piece) until done or stop.is_set(). Used for the PC's own
    engine (model=None) and for the owner's server (model = its name)."""
    body = {'messages': messages, 'stream': True, 'max_tokens': max_tokens, 'temperature': 0.2, 'repeat_penalty': 1.15}
    if model:
        body['model'] = model
    req = urllib.request.Request(base + '/v1/chat/completions', data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
    with _open(req, timeout) as r:
        for raw in r:
            if stop.is_set():
                return
            line = raw.decode('utf-8', 'replace').strip()
            if not line.startswith('data:'):
                continue
            data = line[5:].strip()
            if data == '[DONE]':
                return
            try:
                d = json.loads(data)
                if d.get('error'):
                    raise ServerError('The AI server stopped with an error: ' + str((d['error'] or {}).get('message') if isinstance(d['error'], dict) else d['error'])[:120])
                piece = d['choices'][0].get('delta', {}).get('content') or ''
            except (ValueError, KeyError, IndexError, TypeError, AttributeError):
                continue
            if piece:
                on_text(piece)


def speed(base, model, stop, streamer=stream_chat, tokens=48):
    """Time one short answer. Returns (words/sec after the first word, seconds to the first word, text).
    The first word's wait (loading the model on the server) is reported separately, not counted as slowness."""
    t0 = time.time()
    marks, text = [], []
    def on(p):
        marks.append(time.time()); text.append(p)
    streamer(base, [{'role': 'user', 'content': SPEED_PROMPT}], stop, on, max_tokens=tokens, model=model)
    if stop.is_set():
        raise ServerError('Stopped.')
    if not marks:
        raise ServerError(f'The model “{model}” gave no answer. Try another model, or check it in Ollama.')
    first = marks[0] - t0
    span = marks[-1] - marks[0]
    tps = (len(marks) - 1) / span if len(marks) > 1 and span > 0 else 0.0
    return tps, first, ''.join(text)


def complete_json(base, model, messages, max_tokens=2000, timeout=READ_TIMEOUT):
    """One non-streaming OpenAI-style chat answer as a JSON object (Hisaab Saathi, 2026-12-07). The caller has
    checked the address with ready() just before. Raises ServerError."""
    body = {'model': model, 'messages': messages, 'stream': False, 'max_tokens': max_tokens, 'temperature': 0.1,
            'response_format': {'type': 'json_object'}}
    req = urllib.request.Request(base + '/v1/chat/completions', data=json.dumps(body).encode(),
                                 headers={'Content-Type': 'application/json'})
    with _open(req, timeout) as r:
        try:
            d = json.loads(r.read(4 << 20))
            text = d['choices'][0]['message']['content']
            return json.loads(text)
        except (ValueError, KeyError, IndexError, TypeError):
            raise ServerError('The AI server gave an answer Diwan-e-Hisaab could not read.') from None
