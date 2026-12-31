"""A bone app as a library: one screen of an app that is written in Swift or Kotlin. `bone library ios APP` and `bone library android APP` call this.

    python tools/inside.py ios APP                       on a Mac: build/library/BoneScreen.xcframework
    python tools/inside.py android APP [ABIS]            build/library/BoneScreen.aar, for arm64-v8a or for arm64-v8a,x86_64

How the other app uses it is in docs/guide/inside.md. The iPhone's side is tools/BoneScreen.h with entry/inside.blood, Android's is the class `bone.Screen` below
with droid/inside.blood.

An .aar wants its classes in the form of Java and not in that of Android. No Java compiler is needed for that: the list of classes comes from tools/classes.blood,
and `Java` below writes the few kinds of methods that are in it."""
import io, os, pathlib, plistlib, re, shutil, struct, subprocess, sys, zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "build/library"
WINDOWS = os.name == "nt"
EAR = "java/lang/reflect/InvocationHandler"


def run(*words, **more):
    done = subprocess.run([str(w) for w in words], cwd=ROOT, **more)
    if done.returncode:
        sys.exit(done.returncode)
    return done


def hear(*words, **more):
    return run(*words, stdout=subprocess.PIPE, universal_newlines=True, **more).stdout.strip()


def tool(name, *words):
    return hear(sys.executable, f"tools/{name}.py", *words)


def has(name):
    return f"HAS_{name}: bool = true" in (ROOT / "bone/parts.blood").read_text("utf-8")


# ---- iPhone

# The same as in tools/iphone.sh.
# Network and, below, sqlite3 too: the linker of an app takes out what nobody calls, but that of another app, while it is being written, wants to find all of it.
ALWAYS = ["UIKit", "Foundation", "QuartzCore", "CoreGraphics", "CoreText", "AudioToolbox", "AVFAudio", "MediaPlayer", "Network"]
# For the same reason: the door to an update without a store, which a library does not have. It answers 0.
NO_DOOR = ".globl _bone_ota_door\n.p2align 2\n_bone_ota_door:\n  mov x0, #0\n  ret\n.subsections_via_symbols\n"
SOME = {"OTA": ["Security"], "PLAYER": ["AVFoundation", "CoreMedia"], "PHOTO": ["ImageIO"], "PICTURE": ["CoreImage"], "GIF": ["ImageIO"], "SHADE": ["Metal"], "SIGN": ["AuthenticationServices"]}


def iphone(app, info):
    if info.get("BoneAlarm") or (app / "ios/build.sh").is_file():
        sys.exit("An alarm, and an app with its own ios/build.sh, cannot be a library yet.")
    names = set(ALWAYS)
    for part, more in SOME.items():
        names |= set(more) if has(part) else set()
    if info.get("BoneNotify"):
        names.add("UserNotifications")
    names |= set(re.findall(r"-framework (\S+)", tool("features", "iphone", app / "Info.plist") + " " + tool("addons", "frameworks")))
    shutil.rmtree(OUT, ignore_errors=True)
    # In a folder with the name of the module, so that it does not meet the module.modulemap of another library.
    headers = OUT / "headers"
    (headers / "BoneScreen").mkdir(parents=True)
    shutil.copy(ROOT / "tools/BoneScreen.h", headers / "BoneScreen/BoneScreen.h")
    links = "".join(f'  link framework "{n}"\n' for n in sorted(names)) + '  link "objc"\n  link "sqlite3"\n'
    (headers / "BoneScreen/module.modulemap").write_text(f'module BoneScreen {{\n  header "BoneScreen.h"\n{links}  export *\n}}\n', "utf-8")
    env = dict(os.environ, BLOOD_CC=hear("xcrun", "-f", "clang"), BLOOD_IOS_SDK=hear("xcrun", "--sdk", "iphoneos", "--show-sdk-path"),
               BLOOD_IOS_SIMULATOR_SDK=hear("xcrun", "--sdk", "iphonesimulator", "--show-sdk-path"))
    made = []
    for kind, sdk, target, triple in (("phone", "iphoneos", "ios-arm64", "arm64-apple-ios17.4"), ("sim", "iphonesimulator", "ios-sim-arm64", "arm64-apple-ios17.4-simulator")):
        at, parts = OUT / kind, OUT / kind / "parts"
        parts.mkdir(parents=True)
        # Machine code and not the code of LLVM, because the linker of the other app need not know that of Blood.
        run("blood", "build", "entry", "--release", "--opt=" + os.environ.get("BONE_OPT", "z"), "--emit", "staticlib", "--target", target, "-o", at / "app.a", env=env)
        run(sys.executable, "tools/addons.py", "compile", "iphone", env=dict(env, KIND=kind, SDK=sdk, TRIPLE=triple, PARTS=str(parts), APP=str(app)))
        (at / "door.s").write_text(NO_DOOR, "utf-8")
        run("xcrun", "--sdk", sdk, "clang", "-c", "-target", triple, at / "door.s", "-o", parts / "door.o")
        run("xcrun", "libtool", "-static", "-o", at / "libBoneScreen.a", at / "app.a", *sorted(parts.glob("*.o")))
        made += ["-library", at / "libBoneScreen.a", "-headers", headers]
    run("xcodebuild", "-create-xcframework", *made, "-output", OUT / "BoneScreen.xcframework")
    for name in ("phone", "sim", "headers"):
        shutil.rmtree(OUT / name)
    asks = sorted(k for k in info if k.startswith("NS") and k.endswith("UsageDescription"))
    if asks:
        print("The Info.plist of the other app needs these too: " + ", ".join(asks))
    if (app / "assets").is_dir():
        shutil.copytree(app / "assets", OUT / "assets")
        print("The other app must take what is in build/library/assets into its bundle.")
    print("build/library/BoneScreen.xcframework")


# ---- Android

class Java:
    """One class as a .class file. Version 49 is that of Java 5, in which code needs no map of its stack."""

    def __init__(self, name, above, promise=""):
        self.pool, self.known, self.fields, self.methods = [], {}, [], []
        self.name, self.me, self.above = name, self.type(name), self.type(above)
        self.promise = [self.type(promise)] if promise else []

    def put(self, tag, data):
        if (tag, data) not in self.known:
            self.pool.append(bytes([tag]) + data)
            self.known[tag, data] = len(self.pool)
        return self.known[tag, data]

    def word(self, text):
        data = text.encode()
        return self.put(1, struct.pack(">H", len(data)) + data)

    def type(self, name):
        return self.put(7, struct.pack(">H", self.word(name)))

    def text(self, text):
        return self.put(8, struct.pack(">H", self.word(text)))

    def member(self, tag, on, name, kind):
        """9 a field, 10 a method, 11 one of an interface."""
        both = self.put(12, struct.pack(">HH", self.word(name), self.word(kind)))
        return struct.pack(">H", self.put(tag, struct.pack(">HH", self.type(on), both)))

    def field(self, name, kind, still):
        self.fields.append(struct.pack(">HHHH", 0x9 if still else 0x1, self.word(name), self.word(kind), 0))

    def method(self, name, kind, still=False, code=None, signature="", secret=False):
        """Without `code` it is written in Blood."""
        more = []
        if code is not None:
            room = sum(2 if t in "JD" else 1 for t in takes_of(kind)) + 2
            body = struct.pack(">HHI", 12, room, len(code)) + code + struct.pack(">HH", 0, 0)
            more.append(struct.pack(">HI", self.word("Code"), len(body)) + body)
        if signature:
            more.append(struct.pack(">HIH", self.word("Signature"), 2, self.word(signature)))
        flags = (0x2 if secret else 0x1) | (0x8 if still else 0) | (0x100 if code is None else 0)
        self.methods.append(struct.pack(">HHHH", flags, self.word(name), self.word(kind), len(more)) + b"".join(more))

    def bytes(self):
        head = struct.pack(">IHHH", 0xCAFEBABE, 0, 49, len(self.pool) + 1) + b"".join(self.pool)
        # Public, final, and `super` as every class says today.
        body = struct.pack(">HHHH", 0x31, self.me, self.above, len(self.promise)) + b"".join(struct.pack(">H", p) for p in self.promise)
        return head + body + b"".join(struct.pack(">H", len(x)) + b"".join(x) for x in (self.fields, self.methods)) + struct.pack(">H", 0)


def takes_of(kind):
    return re.findall(r"\[*(?:L[^;]+;|[A-Z])", kind[1:kind.index(")")])


def bare(name):
    """Lbone/Bone; is bone/Bone where a class is meant, and an array stays as it is."""
    return name[1:-1] if name.startswith("L") else name


def small(n):
    return bytes([0x10, n])   # bipush


BOX = {"I": ("java/lang/Integer", "(I)Ljava/lang/Integer;"), "Z": ("java/lang/Boolean", "(Z)Ljava/lang/Boolean;"), "J": ("java/lang/Long", "(J)Ljava/lang/Long;")}


def ends(gives):
    """What a method gives that has nothing to give."""
    return b"\xb1" if gives == "V" else b"\x03\xac" if gives in "ZI" else b"\x01\xb0"


def telling(c, name, kind, gives):
    """Puts the name and what the method was given into a list, and hands that to the listener in `ear`: `telling` in tools/classes.blood."""
    ear = b"\x2a\xb4" + c.member(9, c.name, "ear", f"L{EAR};")
    takes = takes_of(kind)
    code = ear + b"\x01\x01" + small(len(takes) + 1) + b"\xbd" + struct.pack(">H", c.type("java/lang/Object"))
    code += b"\x59" + small(0) + b"\x13" + struct.pack(">H", c.text(name)) + b"\x53"
    at = 1
    for i, t in enumerate(takes):
        load = {"I": 0x15, "Z": 0x15, "J": 0x16}.get(t, 0x19)
        code += b"\x59" + small(i + 1) + bytes([load, at]) + (b"\xb8" + c.member(10, *BOX[t][:1], "valueOf", BOX[t][1]) if t in BOX else b"") + b"\x53"
        at += 2 if t == "J" else 1
    code += b"\xb9" + c.member(11, EAR, "invoke", "(Ljava/lang/Object;Ljava/lang/reflect/Method;[Ljava/lang/Object;)Ljava/lang/Object;") + bytes([4, 0])
    if gives == "V":
        code += b"\x57\xb1"
    elif gives == "Z":
        code += b"\xc0" + struct.pack(">H", c.type("java/lang/Boolean")) + b"\x59" + b"\xc7" + struct.pack(">h", 6) + b"\x57\x03\xac" + b"\xb6" + c.member(10, "java/lang/Boolean", "booleanValue", "()Z") + b"\xac"
    else:
        code += b"\xc0" + struct.pack(">H", c.type(bare(gives))) + b"\xb0"
    # Without a listener nobody is told: over all of it, to the last line.
    return ear + b"\xc6" + struct.pack(">h", 3 + len(code)) + code + ends(gives)


def body(c, above, name, kind, gives, code):
    """The few kinds of `code` in tools/classes.blood that a library may need. None for all others."""
    if code == "return":
        return b"\xb1"
    if number := re.fullmatch(r"int v0 (-?\d+)\|return v0", code):
        return ends(gives) if gives not in "ZI" else small(int(number[1]) & 255) + b"\xac"
    if name == "<init>" and code.startswith("direct p0"):
        takes = takes_of(kind)
        up = b"\x2a" + (b"\x2b" if " p1 : " in code else b"") + b"\xb7" + c.member(10, above, "<init>", kind if " p1 : " in code else "()V")
        if "|keep p1 p0 : " in code:
            return up + b"\x2a\x2b\xb5" + c.member(9, c.name, "ear", takes[0]) + b"\xb1"
        return up + b"\xb1" if code.count("|") == 1 else None
    if code.startswith("take v2 p0 : ") and "interface v2 v0 v0 v1 : " in code:
        return telling(c, name, kind, gives)
    if name == "onCreate" and "text v0 app|static v0 : System.loadLibrary" in code and code.count("|") == 3:
        return (b"\x2a\xb7" + c.member(10, above, "onCreate", "()V") + b"\x13" + struct.pack(">H", c.text("app"))
                + b"\xb8" + c.member(10, "java/lang/System", "loadLibrary", "(Ljava/lang/String;)V") + b"\xb1")
    if c.name == "bone/Box" and name == "dispatchTouchEvent":
        # Number 1 lets go of every touch.
        up = b"\x2a\x2b\xb7" + c.member(10, above, name, kind) + b"\xac"
        return b"\x2a\xb6" + c.member(10, above, "getId", "()I") + b"\x04\x9f" + struct.pack(">h", 3 + len(up)) + up + b"\x03\xac"
    return None


def classes(listed):
    """The classes of tools/classes.blood, by their names."""
    out, c, above = {}, None, ""
    for line in listed.splitlines():
        what, *rest = line.split("\t")
        if what == "class":
            above = bare(rest[1])
            c = out[bare(rest[0])] = Java(bare(rest[0]), above, bare(rest[2]))
        elif what == "field":
            c.field(rest[1], rest[2], rest[0] == "still")
        else:
            name, gives, takes, how, code = rest
            kind = f"({takes.replace(' ', '')}){gives}"
            made = body(c, above, name, kind, gives, code) if code else None
            if code and made is None:
                sys.exit(f"This app uses a part that cannot be in a library for Android yet: its class {c.name} is written only for an app of its own. These are alarms, notifications, "
                         "messages from a server, and files for other apps.")
            c.method(name, kind, how == "still", made)
    return out


def screen():
    """`bone.Screen`, for the other app. In Java:

        public final class Screen {
            private static Consumer<String> heard;
            static { System.loadLibrary("app"); }
            public static void open(Context from, String words, Consumer<String> heard) {
                Screen.heard = heard;
                from.startActivity(new Intent(from, Main.class).putExtra("bone.words", words));
            }
            public static native boolean say(String words);
            public static native void close();
            public static void hear(String text) { if (heard != null) heard.accept(text); }     // Blood calls it
        }"""
    ear, text, intent = "java/util/function/Consumer", "Ljava/lang/String;", "android/content/Intent"
    c = Java("bone/Screen", "java/lang/Object")
    c.field("heard", f"L{ear};", True)
    mine = c.member(9, c.name, "heard", f"L{ear};")
    c.method("<init>", "()V", code=b"\x2a\xb7" + c.member(10, "java/lang/Object", "<init>", "()V") + b"\xb1", secret=True)
    c.method("<clinit>", "()V", True, b"\x13" + struct.pack(">H", c.text("app")) + b"\xb8" + c.member(10, "java/lang/System", "loadLibrary", f"({text})V") + b"\xb1")
    c.method("open", f"(Landroid/content/Context;{text}L{ear};)V", True,
             b"\x2c\xb3" + mine + b"\x2a\xbb" + struct.pack(">H", c.type(intent)) + b"\x59\x2a\x13" + struct.pack(">H", c.type("bone/Main"))
             + b"\xb7" + c.member(10, intent, "<init>", "(Landroid/content/Context;Ljava/lang/Class;)V") + b"\x13" + struct.pack(">H", c.text("bone.words")) + b"\x2b"
             + b"\xb6" + c.member(10, intent, "putExtra", f"({text}{text})L{intent};") + b"\xb6" + c.member(10, "android/content/Context", "startActivity", f"(L{intent};)V") + b"\xb1",
             f"(Landroid/content/Context;{text}L{ear}<{text}>;)V")
    c.method("say", f"({text})Z", True)
    c.method("close", "()V", True)
    c.method("hear", f"({text})V", True,
             b"\xb2" + mine + b"\xc6" + struct.pack(">h", 12) + b"\xb2" + mine + b"\x2a\xb9" + c.member(11, ear, "accept", "(Ljava/lang/Object;)V") + bytes([2, 0]) + b"\xb1")
    return c


def manifest(info_file):
    """That of an app, without what belongs to the other app: its name, its look, its start and its links."""
    text = (ROOT / "tools/AndroidManifest.xml").read_text("utf-8")
    for name, stays in (("alarm", False), ("notes", False), ("either", False), ("share", False), ("fold", has("FOLD"))):
        if not stays:
            text = re.sub(rf"[ \t]*<!-- {name}\b.*?<!-- end of {name} -->\n", "", text, flags=re.S)
    at = OUT / "AndroidManifest.xml"
    at.write_bytes(text.encode())
    run(sys.executable, "tools/features.py", "android", info_file, at, OUT / "res")
    run(sys.executable, "tools/addons.py", "manifest", at)
    text = at.read_text("utf-8").replace("{id}", "${applicationId}")
    text = re.sub(r"<manifest [^>]*>", '<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="bone.screen">', text, count=1)
    text = re.sub(r"<uses-sdk [^>]*>", '<uses-sdk android:minSdkVersion="28"/>', text, count=1)
    text = re.sub(r"<application [^>]*>", "<application>", text, count=1)
    page = re.search(r'<activity android:name="bone\.Main".*?</activity>', text, re.S)
    # So is the menu on the icon, whose files are not in the library.
    ours = re.sub(r"\s*<intent-filter.*?</intent-filter>|\s*<meta-data android:name=\"android\.app\.shortcuts\"[^>]*/>", "", page[0], flags=re.S).replace('android:launchMode="singleTask" android:exported="true"',
        'android:launchMode="singleTop" android:exported="false" android:enableOnBackInvokedCallback="true" android:theme="@android:style/Theme.DeviceDefault.NoActionBar"')
    at.write_bytes(text.replace(page[0], ours).encode())
    return at


def android(app, info, abis):
    for key in ("BoneAlarm", "BoneNotify", "BonePush", "BoneShop", "BonePins"):
        if info.get(key):
            sys.exit(f"{key} cannot be in a library for Android yet. The other app can do that itself and tell the screen of it.")
    if code := tool("addons", "code", "android", app):
        sys.exit(f"Add-ons with Java, Kotlin or libraries of their own cannot be in a library for Android yet: {code}")
    ndk = pathlib.Path(os.environ.get("ANDROID_NDK_HOME", ""))
    if not os.environ.get("ANDROID_NDK_HOME") or not ndk.is_dir():
        sys.exit("ANDROID_NDK_HOME does not name the folder of the Android NDK. `bone doctor` says what is missing.")
    clang = next(iter(sorted(ndk.glob("toolchains/llvm/prebuilt/*/bin/clang" + (".exe" if WINDOWS else "")))), None)
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    libraries = {}
    for abi in abis.split(","):
        target = {"arm64-v8a": "android-arm64", "x86_64": "android-x64"}.get(abi) or sys.exit(f"There are arm64-v8a and x86_64, not {abi}.")
        # The same clang as in tools/android.sh.
        env = dict(os.environ, BLOOD_CC=str(clang)) if WINDOWS and clang else None
        run("blood", "build", "droid", "--release", "--opt=" + os.environ.get("BONE_OPT", "z"), "--lto=full", "--emit", "cdylib", "--target", target, "-o", OUT / f"{abi}.so", env=env)
        libraries[abi] = (OUT / f"{abi}.so").read_bytes()
    wants = tool("features", "classes", app / "Info.plist").split()
    wants += [want for part, want in (("TOUCHES", "box"), ("PLAYER", "player"), ("FINDS", "link"), ("BLUR", "glass"), ("READER", "reader"), ("SHARE", "share"), ("PAPER", "paper")) if has(part)]
    # This one runs here, so it needs a clang for this computer.
    env = dict(os.environ, BLOOD_CC=str(clang)) if not WINDOWS and clang and not shutil.which("clang") and "BLOOD_CC" not in os.environ else None
    run("blood", "run", "tools/classes.blood", "--", OUT / "classes.txt", *wants, env=env)
    made = classes((OUT / "classes.txt").read_text("utf-8"))
    made["bone/Screen"] = screen()
    jar = io.BytesIO()
    with zipfile.ZipFile(jar, "w", zipfile.ZIP_DEFLATED) as z:
        for name, c in made.items():
            z.writestr(name + ".class", c.bytes())
    text = manifest(app / "Info.plist").read_bytes()
    with zipfile.ZipFile(OUT / "BoneScreen.aar", "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("AndroidManifest.xml", text)
        z.writestr("classes.jar", jar.getvalue())
        z.writestr("R.txt", "")
        # Blood finds the classes and what is in them by their names.
        z.writestr("proguard.txt", "-keep class bone.** { *; }\n")
        for abi, data in libraries.items():
            z.writestr(f"jni/{abi}/libapp.so", data)
        for file in sorted((app / "assets").rglob("*")) if (app / "assets").is_dir() else []:
            if file.is_file():
                z.write(file, "assets/" + file.relative_to(app / "assets").as_posix())
    for file in OUT.iterdir():
        if file.name != "BoneScreen.aar":
            shutil.rmtree(file) if file.is_dir() else file.unlink()
    print("build/library/BoneScreen.aar")


def main(words):
    if len(words) < 2 or words[0] not in ("ios", "android"):
        sys.exit(__doc__)
    phone, app = words[0], pathlib.Path(words[1]).resolve()
    info = plistlib.loads((app / "Info.plist").read_bytes())
    # Also for an app that has no words for the other one.
    os.environ["BONE_INSIDE"] = "1"
    run(sys.executable, "tools/names.py", app)
    run(sys.executable, "tools/addons.py", "check", "iphone" if phone == "ios" else "android", app / "Info.plist")
    run("blood", "pkg", "lock", stdout=subprocess.DEVNULL)
    if phone == "ios":
        iphone(app, info)
    else:
        android(app, info, words[2] if len(words) > 2 else "arm64-v8a")


if __name__ == "__main__":
    main(sys.argv[1:])
