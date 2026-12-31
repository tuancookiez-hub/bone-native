"""Sends a bundle to the internal test of Google Play, for `bone publish android`. Only that track, so nothing here can reach the people in the store.

It speaks Google's own interface with nothing but Python itself: https://developers.google.com/android-publisher/api-ref/rest
The key is the .json file of a service account: https://developers.google.com/android-publisher/getting_started
How such an account gets its pass: https://developers.google.com/identity/protocols/oauth2/service-account

It was tried against a small stand-in on this computer (tools/publish_test.py), and never with a real account."""
import base64, hashlib, json, pathlib, re, time, urllib.error, urllib.parse, urllib.request

from addons import Wrong

SCOPE = "https://www.googleapis.com/auth/androidpublisher"
PASS, PLAY = "https://oauth2.googleapis.com/token", "https://androidpublisher.googleapis.com"
# Google's page on tracks calls the internal test `qa`, and many tools know it as `internal`. The app's own list decides.
# https://developers.google.com/android-publisher/tracks
INTERNAL = ("internal", "qa")


# ---------------------------------------------------------------- the signature: RSA with SHA-256, as RFC 8017 says in 8.2.1

SHA256 = bytes.fromhex("3031300d060960864801650304020105000420")


def piece(data, at):
    """One piece of DER: where its content begins and ends."""
    size, at = data[at + 1], at + 2
    if size > 127:
        many = size & 127
        size, at = int.from_bytes(data[at:at + many], "big"), at + many
    if at + size > len(data):
        raise ValueError("cut off")
    return at, at + size


def numbers(pem):
    """The modulus and both exponents of a private key, from its text."""
    found = re.search(r"-----BEGIN (RSA )?PRIVATE KEY-----(.+?)-----END", pem, re.S)
    try:
        data = base64.b64decode("".join(found[2].split()), validate=True)
        at, _ = piece(data, 0)
        if not found[1]:
            # Around the key itself there is a version and the kind of key.
            for _ in range(2):
                at = piece(data, at)[1]
            at, _ = piece(data, piece(data, at)[0])
        out = []
        for _ in range(4):
            a, at = piece(data, at)
            out.append(int.from_bytes(data[a:at], "big"))
        if out[1].bit_length() < 2048:
            raise ValueError("too short")
        return out[1:]
    except (TypeError, ValueError, IndexError):
        raise Wrong("The private key in the file of the service account cannot be read. Make a new key for the account, as JSON.")


def sign(pem, data):
    n, e, d = numbers(pem)
    size = (n.bit_length() + 7) // 8
    end = SHA256 + hashlib.sha256(data).digest()
    block = int.from_bytes(b"\0\1" + b"\xff" * (size - len(end) - 3) + b"\0" + end, "big")
    done = pow(block, d, n)
    if pow(done, e, n) != block:
        raise Wrong("The private key in the file of the service account does not fit itself. Make a new one.")
    return done.to_bytes(size, "big")


def flat(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=")


def account(file):
    """The file of a service account, looked at. It is never shown."""
    try:
        table = json.loads(pathlib.Path(file).read_text("utf-8"))
    except (OSError, ValueError):
        raise Wrong(f"{file} cannot be read as the .json file of a service account.")
    if not isinstance(table, dict) or table.get("type") != "service_account" or not all(isinstance(table.get(k), str) for k in ("client_email", "private_key")):
        raise Wrong(f"{file} is no key of a service account. In Google Cloud: Service accounts, the account, Keys, Add key, JSON.")
    return table


# ---------------------------------------------------------------- the interface


class Same(urllib.request.HTTPRedirectHandler):
    """The pass goes to nobody else."""
    def redirect_request(self, *_):
        return None


WEB = urllib.request.build_opener(Same)


class Refused(Wrong):
    pass


class Google:
    def __init__(self, table, package, play=PLAY, door=PASS):
        self.table, self.package, self.play, self.door, self.token, self.edit = table, package, play, door, None, None

    def ask(self, method, url, data=None, kind="application/json", size=None):
        head = {"Content-Type": kind, "User-Agent": "bone"}
        if self.token:
            head["Authorization"] = "Bearer " + self.token
        if size is not None:
            head["Content-Length"] = str(size)
        try:
            with WEB.open(urllib.request.Request(url, data=data, method=method, headers=head), timeout=900) as answer:
                text = answer.read()
        except urllib.error.HTTPError as error:
            with error:
                said = error.read(100_000).decode("utf-8", "replace")
            try:
                table = json.loads(said)["error"]
                said = table["message"] if isinstance(table, dict) else f"{table}: {json.loads(said).get('error_description', '')}"
            except (ValueError, KeyError, TypeError):
                said = said[:300]
            raise Refused(f"Google Play answered {error.code}: {said}")
        except OSError as error:
            raise Wrong(f"Google does not answer: {getattr(error, 'reason', error)}")
        return json.loads(text) if text.strip() else {}

    def come_in(self):
        now = int(time.time())
        words = {"iss": self.table["client_email"], "scope": SCOPE, "aud": self.door, "iat": now, "exp": now + 3600}
        head = {"alg": "RS256", "typ": "JWT", **({"kid": self.table["private_key_id"]} if self.table.get("private_key_id") else {})}
        text = b".".join(flat(json.dumps(part, separators=(",", ":")).encode()) for part in (head, words))
        form = urllib.parse.urlencode({"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": (text + b"." + flat(sign(self.table["private_key"], text))).decode()})
        self.token = self.ask("POST", self.door, form.encode(), "application/x-www-form-urlencoded")["access_token"]

    def at(self, more="", upload=False):
        return f"{self.play}{'/upload' if upload else ''}/androidpublisher/v3/applications/{urllib.parse.quote(self.package)}/edits/{self.edit}{more}"

    def __enter__(self):
        """Opens what Google calls an edit. Nothing counts before `commit`."""
        self.come_in()
        try:
            self.edit = self.ask("POST", self.at()[:-len("/None")], b"{}")["id"]
        except Refused as error:
            raise Wrong(f"{error}\nThe app must be in the Play Console already, with its first bundle put in by hand there, and {self.table['client_email']} must be invited under Users and permissions, with the right to release to testing tracks.")
        return self

    def __exit__(self, *_):
        """What was not committed is thrown away."""
        if self.edit:
            try:
                self.ask("DELETE", self.at())
            except Wrong:
                pass                            # Google lets it end by itself

    def known(self):
        """The numbers of all builds that Google has, and what it calls the internal test."""
        numbers_ = [int(b["versionCode"]) for kind in ("bundles", "apks") for b in self.ask("GET", self.at("/" + kind)).get(kind, [])]
        tracks = [t["track"] for t in self.ask("GET", self.at("/tracks")).get("tracks", [])]
        return numbers_, next((name for name in INTERNAL if name in tracks), INTERNAL[-1])

    def send(self, bundle, name, number, may_review=False):
        """Puts the bundle into the internal test. Returns "sent", or "draft" when a person has to press the last button."""
        _, track = self.known()
        with open(bundle, "rb") as file:
            it = self.ask("POST", self.at("/bundles?uploadType=media", upload=True), file, "application/octet-stream", bundle.stat().st_size)
        if int(it["versionCode"]) != number:
            raise Wrong(f"Google reads the number {it['versionCode']} in the bundle and not {number}, so nothing was released.")
        for status in ("completed", "draft"):
            body = {"track": track, "releases": [{"name": name, "versionCodes": [str(number)], "status": status}]}
            try:
                self.ask("PUT", self.at("/tracks/" + track), json.dumps(body).encode())
                self.commit(may_review)
                return {"completed": "sent", "draft": "draft"}[status]
            except Refused as error:
                # An app that was never released takes only drafts.
                if status == "draft" or "draft app" not in str(error):
                    raise

    def commit(self, may_review):
        """The usual way would cancel a review that is going on and send everything that waits, so both are switched off.
        https://developers.google.com/android-publisher/api-ref/rest/v3/edits/commit"""
        rules = "changesInReviewBehavior=ERROR_IF_IN_REVIEW" + ("" if may_review else "&changesNotSentForReview=true")
        try:
            self.ask("POST", self.at(":commit?" + rules), b"")
        except Refused as error:
            if "must not be set" in str(error):
                raise Wrong("For this app Google looks at every change by itself, also at one for the internal test, and takes none without that. So nothing was sent.\n"
                            "If that is fine with you, add --google-may-review. What else waits in the Play Console under Publishing overview may then go to review with it, so look there first.")
            raise
        self.edit = None
