"""bone github: lets GitHub's computers build the app after each push, for Android and the iPhone, and send it to TestFlight when you say so.

    bone github [APP]             writes .github/workflows/build.yml and .github/bone.sh, and bone.version when the app has none
    bone github --again [APP]     writes the two anew, over changes of yours

A new app gets them from `bone new`, because somebody without a Mac needs them for the iPhone, and nobody looks for what they do not know of. They do nothing until
the app is pushed to GitHub. Nothing is sent by this command, and there are no secrets in the files."""
import pathlib, re

import doctor

HERE = doctor.ROOT / "tools/on_github"


def top(app):
    """The folder of the git that the app is in, or None. GitHub only looks there for workflows."""
    return next((p for p in (app, *app.parents) if (p / ".git").exists()), None)


def write(app, at, again=False):
    """Puts the files below `at`. Returns those that were there already and are different, which stay unless `again`."""
    inside = app.relative_to(at).as_posix()
    # Several apps in one git have a workflow each.
    name = "build" if inside == "." else "build-" + re.sub(r"[^A-Za-z0-9-]+", "-", inside).strip("-").lower()
    flow = (HERE / "build.yml").read_text("utf-8")
    if inside != ".":
        flow = flow.replace('APP: "."', "APP: '" + inside.replace("'", "''") + "'").replace("name: Build\n", f"name: Build {name[6:]}\n", 1)
    stays = []
    for path, text in ((f".github/workflows/{name}.yml", flow), (".github/bone.sh", (HERE / "bone.sh").read_text("utf-8"))):
        file = at / path
        if file.is_file() and file.read_text("utf-8") != text and not again:
            stays.append(path)
            continue
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(text.encode())
    if not (app / "bone.version").is_file():
        remember(app)
    return stays


def remember(app):
    """Notes in bone.version which Bone Native the app was made with."""
    try:
        import move
    except ImportError:
        # Without `bone move` nobody else writes that file.
        (app / "bone.version").write_bytes(f"{doctor.VERSION}\n# The Bone Native that this app was made with. Keep it with the app.\n".encode())
    else:
        move.remember(app)


def main(words, take_app):
    if words and words[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    again = "--again" in words
    app = take_app([w for w in words if w != "--again"])
    at = top(app) or app
    stays = write(app, at, again)
    for path in stays:
        print(f"{at / path} has changes of yours and stays. `bone github --again` writes it anew.")
    if not stays:
        print(f"GitHub builds the app after each push: the files are in {at / '.github'}. Commit them. To the iPhone: {doctor.ROOT / 'docs/guide/without-a-mac.md'}")
    return 0
