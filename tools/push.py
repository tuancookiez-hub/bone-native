"""Sends one notification to one phone, to try it. A real app does this from its own server.

    python tools/push.py iphone BUNDLE_ID ADDRESS "Title" "Text" order=7
    python tools/push.py android ADDRESS "Title" "Text" order=7

ADDRESS is what the app heard as `PushNews.Address`. With "" for the title and the text only the data goes there, and nothing shows.
Options: --badge 3 (iPhone), --development (iPhone: for an app that does not come from TestFlight or the App Store), --dry (shows what would be sent).

The keys come from the environment only, as text and not as a file name. They are never printed, written down or put into a command line:
    iPhone:   APNS_KEY (the text of AuthKey_X.p8), APNS_KEY_ID, APNS_TEAM_ID. Apple Developer, Keys, with "Apple Push Notifications service"
    Android:  FIREBASE_ACCOUNT (the JSON of a service account). Firebase console, project settings, service accounts
In a shell:   APNS_KEY="$(cat AuthKey_X.p8)" APNS_KEY_ID=X APNS_TEAM_ID=T python tools/push.py ...

It needs nothing but Python; for the iPhone also curl with HTTP/2, which macOS and Windows have."""
import argparse, base64, hashlib, json, os, secrets, subprocess, sys, time, urllib.error, urllib.parse, urllib.request

# The curve on which Apple's keys lie (P-256).
P = 2**256 - 2**224 + 2**192 + 2**96 - 1
N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
G = (0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296, 0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5)


def add(a, b):
    if a is None or b is None:
        return a or b
    if a[0] == b[0]:
        if (a[1] + b[1]) % P == 0:
            return None
        slope = (3 * a[0] * a[0] - 3) * pow(2 * a[1], -1, P)
    else:
        slope = (b[1] - a[1]) * pow(b[0] - a[0], -1, P)
    x = (slope * slope - a[0] - b[0]) % P
    return x, (slope * (a[0] - x) - a[1]) % P


def times(k, point):
    out = None
    while k:
        if k & 1:
            out = add(out, point)
        point = add(point, point)
        k >>= 1
    return out


def pieces(data):
    """The pieces of a list in the old form (DER) in which keys are written: their kind and content."""
    out, at = [], 0
    while at < len(data):
        kind, size, at = data[at], data[at + 1], at + 2
        if size > 127:
            many = size - 128
            size, at = int.from_bytes(data[at:at + many], "big"), at + many
        out.append((kind, data[at:at + size]))
        at += size
    return out


def private(pem):
    """What is inside a key file: PKCS 8, a list of a version, the kind of key, and the key itself as a list."""
    body = "".join(line for line in pem.replace("\\n", "\n").splitlines() if "-----" not in line)
    return pieces(pieces(pieces(pieces(base64.b64decode(body))[0][1])[2][1])[0][1])


def b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def ticket(head, claims, sign):
    """A signed note that says who is asking (JWT)."""
    text = b64(json.dumps(head).encode()) + "." + b64(json.dumps(claims).encode())
    return text + "." + b64(sign(text.encode()))


def sign_apple(pem):
    d = int.from_bytes(private(pem)[1][1], "big")

    def sign(text):
        z = int.from_bytes(hashlib.sha256(text).digest(), "big")
        while True:
            k = secrets.randbelow(N - 1) + 1
            r = times(k, G)[0] % N
            s = pow(k, -1, N) * (z + r * d) % N
            if r and s:
                return r.to_bytes(32, "big") + s.to_bytes(32, "big")
    return sign


def sign_google(pem):
    numbers = [int.from_bytes(content, "big") for _, content in private(pem)]
    n, d = numbers[1], numbers[3]
    size = (n.bit_length() + 7) // 8

    def sign(text):
        # The words before the checksum say that it is SHA-256.
        end = bytes.fromhex("3031300d060960864801650304020105000420") + hashlib.sha256(text).digest()
        return pow(int.from_bytes(b"\x00\x01" + b"\xff" * (size - len(end) - 3) + b"\x00" + end, "big"), d, n).to_bytes(size, "big")
    return sign


def env(name):
    value = os.environ.get(name, "")
    if not value:
        sys.exit(f"{name} is not set. See the head of tools/push.py.")
    return value


def iphone(o, data):
    aps = {}
    if o.title or o.text:
        aps = {"alert": {"title": o.title, "body": o.text}, "sound": "default"}
    else:
        aps = {"content-available": 1}
    if o.badge is not None:
        aps["badge"] = o.badge
    body = json.dumps({**data, "aps": aps}, ensure_ascii=False)
    if o.dry:
        return print(body)
    note = ticket({"alg": "ES256", "kid": env("APNS_KEY_ID")}, {"iss": env("APNS_TEAM_ID"), "iat": int(time.time())}, sign_apple(env("APNS_KEY")))
    quiet = not (o.title or o.text)
    host = "api.sandbox.push.apple.com" if o.development else "api.push.apple.com"
    if not all(c in "0123456789abcdefABCDEF" for c in o.address):
        sys.exit("an iPhone's address is made of the digits 0 to 9 and a to f")
    # curl reads all this from its input, so that the ticket is in no list of running programs.
    quoted = lambda s: '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'
    lines = ["http2", "silent", "show-error", f"url = {quoted(f'https://{host}/3/device/{o.address}')}", f"header = {quoted('authorization: bearer ' + note)}",
             f"header = {quoted('apns-topic: ' + o.app)}", f"header = {quoted('apns-push-type: ' + ('background' if quiet else 'alert'))}",
             f"header = {quoted('apns-priority: ' + ('5' if quiet else '10'))}", f"data-binary = {quoted(body)}", f"write-out = {quoted(chr(92) + 'n%{http_code}')}"]
    done = subprocess.run(["curl", "--config", "-"], input="\n".join(lines).encode(), capture_output=True)
    if done.returncode:
        sys.exit("curl: " + done.stderr.decode(errors="replace").strip())
    answer, _, code = done.stdout.decode(errors="replace").rpartition("\n")
    if code != "200":
        sys.exit(f"Apple says no ({code}): {answer.strip()}\nBadDeviceToken: try with or without --development.")
    print("Apple has taken it")


def ask(url, data, headers):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data, headers), timeout=30) as answer:
            return json.loads(answer.read())
    except urllib.error.HTTPError as error:
        sys.exit(f"Google says no ({error.code}): {error.read().decode(errors='replace')}")


def android(o, data):
    message = {"fid": o.address, "android": {"priority": "high"}}
    if o.title or o.text:
        message["notification"] = {"title": o.title, "body": o.text}
    if data:
        message["data"] = data
    if o.dry:
        return print(json.dumps({"message": message}, ensure_ascii=False))
    account = json.loads(env("FIREBASE_ACCOUNT"))
    shop, now = "https://oauth2.googleapis.com/token", int(time.time())
    claims = {"iss": account["client_email"], "scope": "https://www.googleapis.com/auth/firebase.messaging", "aud": shop, "iat": now, "exp": now + 600}
    note = ticket({"alg": "RS256", "typ": "JWT"}, claims, sign_google(account["private_key"]))
    form = urllib.parse.urlencode({"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": note}).encode()
    pass_ = ask(shop, form, {})["access_token"]
    ask(f"https://fcm.googleapis.com/v1/projects/{account['project_id']}/messages:send", json.dumps({"message": message}).encode(),
        {"Authorization": f"Bearer {pass_}", "Content-Type": "application/json"})
    print("Google has taken it")


args = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
kinds = args.add_subparsers(dest="phone", required=True)
for name in ("iphone", "android"):
    one = kinds.add_parser(name)
    if name == "iphone":
        one.add_argument("app", help="the app's CFBundleIdentifier")
        one.add_argument("--badge", type=int)
        one.add_argument("--development", action="store_true")
    one.add_argument("address")
    one.add_argument("title")
    one.add_argument("text")
    one.add_argument("data", nargs="*", help="name=text")
    one.add_argument("--dry", action="store_true")
options = args.parse_args()
if any("=" not in d for d in options.data):
    sys.exit("data is written as name=text")
{"iphone": iphone, "android": android}[options.phone](options, dict(d.split("=", 1) for d in options.data))
