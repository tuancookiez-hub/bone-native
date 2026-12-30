"""Chooses the versions of Google's libraries and writes them down with their checksums, for tools/libs.sh:

    python tools/libs/lock.py STORE      reads the shops of Google and of Maven, downloads into STORE, writes tools/libs/lock.txt

Only whoever wants newer versions runs this: change WANTED, run it, look at the difference in lock.txt. A build never does; it takes what lock.txt
says and refuses a file with another checksum. Nothing of what is downloaded is run here.

    python tools/libs/lock.py STORE ADDON      the same for an add-on that you make (`bone addon-libs`): from android.libraries in its addon.json, into its
                                               file libraries.lock"""
import concurrent.futures, hashlib, json, pathlib, re, sys, urllib.error, urllib.request
import xml.etree.ElementTree as xml

WANTED = {"shop": "com.android.billingclient:billing:9.2.1", "push": "com.google.firebase:firebase-messaging:26.0.3"}
GOOGLE, CENTRAL = "https://dl.google.com/dl/android/maven2", "https://repo1.maven.org/maven2"
here, store = pathlib.Path(__file__).resolve().parent, pathlib.Path(sys.argv[1]).resolve()
ADDON = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else None
if ADDON:
    WANTED = {f"addon{i}": text for i, text in enumerate(json.loads((ADDON / "addon.json").read_text("utf-8-sig")).get("android", {}).get("libraries", []))}
    for text in WANTED.values():
        if not re.fullmatch(r"[\w.-]+:[\w.-]+:[\w.+-]+", text):
            sys.exit(f"{text} is not of the form group:name:version")
    if not WANTED:
        (ADDON / "libraries.lock").unlink(missing_ok=True)
        sys.exit("addon.json names no android.libraries, so there is no libraries.lock.")
NS = {"m": "http://maven.apache.org/POM/4.0.0"}
known = {}


def get(url):
    with urllib.request.urlopen(url, timeout=60) as answer:
        return answer.read()


def pom(group, name, version):
    """What this library is, and what it needs."""
    key = (group, name, version)
    if key in known:
        return known[key]
    path = f"{group.replace('.', '/')}/{name}/{version}/{name}-{version}"
    for shop in (GOOGLE, CENTRAL):
        try:
            text = get(f"{shop}/{path}.pom")
            break
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise
    else:
        sys.exit(f"{group}:{name}:{version} is in neither shop")
    tree = xml.fromstring(text)
    needs = []
    for d in tree.findall("m:dependencies/m:dependency", NS):
        field = lambda tag: d.findtext(f"m:{tag}", None, NS)
        if (field("scope") or "compile") in ("compile", "runtime") and field("optional") != "true":
            found = re.sub(r"[\[\]() ]", "", field("version") or "").split(",")[0]
            if found and "$" not in found:
                # These become paths below, and whoever put the library into the shop chose them.
                if not all(re.fullmatch(r"[\w.+-]+", one or "") for one in (field("groupId"), field("artifactId"), found)):
                    sys.exit(f"{group}:{name}:{version} needs {field('groupId')}:{field('artifactId')}:{found}, which is no name of a library")
                needs.append((field("groupId"), field("artifactId"), found))
    known[key] = (shop, path, tree.findtext("m:packaging", "jar", NS), needs)
    return known[key]


def order(version):
    """1.2.0-beta comes before 1.2.0."""
    main, _, rest = version.partition("-")
    return [int(n) for n in re.findall(r"\d+", main)], not rest or rest in ("jre", "android"), rest


def newest(roots):
    """Of each library the newest version that anything asks for, as Gradle does it."""
    chosen = {}
    while True:
        seen, line = {}, list(roots)
        while line:
            group, name, version = line.pop()
            best = max([version, chosen.get((group, name), version)], key=order)
            if (group, name) in seen and order(seen[group, name]) >= order(best):
                continue
            seen[group, name] = best
            line += pom(group, name, best)[3]
        if seen == chosen:
            return chosen
        chosen = {k: max(v, chosen.get(k, v), key=order) for k, v in seen.items()}


def closure(root, versions):
    found, line = set(), [root]
    while line:
        key = line.pop()
        if key not in found and key in versions:
            found.add(key)
            line += [(g, n) for g, n, _ in pom(*key, versions[key])[3]]
    return found


def fetch(item):
    (group, name), version = item
    shop, path, packaging, _ = known[group, name, version]
    kind = "aar" if packaging == "aar" else "jar"
    data = get(f"{shop}/{path}.{kind}")
    mine = hashlib.sha256(data).hexdigest()
    try:
        theirs = get(f"{shop}/{path}.{kind}.sha256").decode().split()[0]
    except urllib.error.HTTPError:
        theirs = ""
    if theirs and theirs != mine:
        sys.exit(f"{name} {version}: the checksum of the shop is another one")
    folder = store / mine
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}-{version}.{kind}").write_bytes(data)
    return (group, name), (mine, f"{shop}/{path}.{kind}")


roots = {feature: tuple(text.split(":")) for feature, text in WANTED.items()}
versions = newest(roots.values())
# Some libraries come once for Android and once for other machines. Their common entry names both.
versions = {k: v for k, v in versions.items() if not (k[1].endswith("-jvm") and (k[0], k[1][:-4] + "-android") in versions)}
users = {feature: closure(root[:2], versions) for feature, root in roots.items()}
with concurrent.futures.ThreadPoolExecutor(8) as pool:
    files = dict(pool.map(fetch, versions.items()))
if ADDON:
    lines = [" ".join(files[key]) for key in sorted(files) if any(key in who for who in users.values())]
    head = "# The SHA-256 of each library from Maven that this add-on needs, and where it is. Written by `bone addon-libs`."
    (ADDON / "libraries.lock").write_bytes(("\n".join([head, *lines]) + "\n").encode())
    print(len(lines), "libraries in", ADDON / "libraries.lock")
    sys.exit()
lines = ["# Which app needs it, the SHA-256 of the file, and where it is. Written by tools/libs/lock.py."]
for key in sorted(files):
    who = ",".join(f for f in WANTED if key in users[f])
    if who:
        lines.append(" ".join([who, *files[key]]))
(here / "lock.txt").write_bytes(("\n".join(lines) + "\n").encode())
print(len(lines) - 1, "libraries")
