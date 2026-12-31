# Your first app

From nothing to an app of your own on the screen, in the browser of your computer. You need no phone, no Mac, and no knowledge of programming for the first five steps. They take about ten minutes, most of it waiting for downloads.

## 1. Open a terminal

A terminal is a window in which you type commands. Each one ends with the Enter key.

- **Windows:** press the Windows key, type `powershell`, press Enter
- **Mac:** press Command and the space bar, type `terminal`, press Enter
- **Linux:** you know where it is

**You should see** a window with a line that waits for you to type.

## 2. Get Bone Native

Copy the line for your computer into the terminal and press Enter.

Windows:

```powershell
irm https://raw.githubusercontent.com/tuancookiez-hub/bone-native/main/tools/setup.ps1 | iex
```

Mac and Linux:

```sh
curl -fsSL https://raw.githubusercontent.com/tuancookiez-hub/bone-native/main/tools/setup.sh | sh
```

It says what it is going to load and how much, and asks before it goes on. On Windows that is about 450 MB, elsewhere less: the language Blood, the compiler Clang, and what belongs to them. Then it asks whether the command `bone` may work in every terminal. Answer both with Enter.

Nothing is installed for the whole computer, and you never need an administrator. Everything is in one folder, `%LOCALAPPDATA%\BoneNative` on Windows and `~/.bone-native` elsewhere. How to get rid of it is [below](#taking-it-away-again).

**You should see**, at the end, a list that begins with these lines. That something is missing for building iPhone and Android apps is fine: you do not need it yet.

```
Writing and testing apps: ready
Seeing them in the browser: ready
```

If it says that something is missing there, the line tells what to do. After that, `bone doctor` shows the list again. On a Mac it may ask for `xcode-select --install`, Apple's own small package for programs, and on Linux for `gcc`.

## 3. Make the app

**Open a new terminal**, because the old one does not know the command `bone` yet. Then:

```sh
bone new shopping --name "Shopping" --id com.example.shopping --browser
```

This makes a folder `shopping` with a small app in it. The name is what stands below the icon. The id is the app's own name in the stores. Nobody sees it, and it only matters once you publish.

**You should see** a line that begins with `Shopping is in` and tells where the folder is. Then your browser opens. The first time, the app takes up to a minute to appear.

## 4. Look at it

**You should see** several phones side by side, each with a large 0 and a red button, "One more". Press the button with the mouse: the number goes up, on all phones at once.

One phone is large. Press a small one to change places. Under "Settings" are dark, and large letters.

Leave the terminal open. It watches your files, and the browser needs it. `q` and Enter end it, and `bone dev --browser` in the app's folder starts it again.

## 5. Change it

Open the file `app.blood` in the folder `shopping` with any editor for plain text. Notepad will do, or [Visual Studio Code](https://code.visualstudio.com), but not Word. Look for this line:

```blood
        v.button("add", "One more", .Add, red)
```

Write `"Add one"` in place of `"One more"`, and save the file.

**You should see** the new word on the button after a few seconds, while the number stays as it was. That is all there is to it: change, save, look.

Now make a mistake on purpose. Take away the last bracket of that line and save. **You should see** a message over the phone, with the file and the number of the line. Put the bracket back, save, and it is gone.

You have an app, and you have changed it. From here you can go two ways:

- **Begin with more.** `bone new --starters` lists four small, finished apps to change into your own: a list, signing in, tabs, and a shop. For example `bone new my-shop --starter shop --browser`.
- **Learn how it works,** with the next steps.

## 6. The three parts of an app

From here on the counter becomes a shopping list: type a thing, add it, tick it off, swipe it away. It is still there tomorrow. The finished app is [`examples/list`](../../examples/list/app.blood).

An app is a **state**, **messages** that change it, and a function that **draws** it. Put this into `app.blood`, in place of everything that is there:

```blood
namespace app

pub struct State { draft: str = "" }

pub enum Msg { Draft(str) }

/// What a message changes.
pub fn on(mut s: State, move msg: Msg, mut cmds: bone.Cmds<Msg>) {
    match move msg {
        .Draft(text) => { s.draft = move text }
    }
}

/// What the screen looks like now.
pub fn draw(s: State, mut v: bone.View<Msg>) {
    let page = bone.Style { flex: 1.0, background: v.paper(), padding_top: v.env.top + 16.0 }
    v.col("page", page) { mut v =>
        v.text("title", "Shopping", bone.Style { margin_x: 20.0, ..bone.TITLE })
        v.row("new", bone.Style { gap: 10.0, padding: 20.0 }) { mut v =>
            let field = bone.Style { flex: 1.0, padding: 12.0, radius: 12.0, font_size: 17.0, color: v.ink(), background: v.ink().fade(0.07) }
            v.field("draft", s.draft, bone.Field { placeholder: "What do you need?", return_key: .Done }, field) { move text => .Draft(move text) }
        }
    }
}

/// This app is silent.
pub struct Sound {}
pub fn Sound.new() -> Sound { Sound {} }
pub fn Sound.step(mut s: Sound, knobs: [f32; 64]) -> (f32, f32) { (0.0, 0.0) }
```

The file `app_tests.blood` still tests the counter. Empty it down to its first line, `namespace app`, and save both.

**You should see** the title Shopping, and a field in which you can type.

- Whatever happens on the screen becomes a message. `on` changes the state, then `draw` runs again. You never change a view yourself.
- Every view has a name, such as `"draft"`. Views beside each other need different names.
- `v.env.top` is the part of the screen under the clock. `v.paper()` and `v.ink()` are the background and the letters, in light and in dark.
- Every app has a `Sound`. This one plays silence.

## 7. Things in the list

Above the state goes a thing, and the state gets a list of them:

```blood
pub struct Item { name: str, done: bool = false }

pub struct State { items: Vec<Item> = [], draft: str = "" }

pub enum Msg { Draft(str), Add, Tick(u64), Remove(u64), Loaded(str) }

const GREEN: bone.Color = bone.rgb(0x1E7B4F)
```

In `on`, below `.Draft`, `.Add` puts what was typed into the list:

```blood
        .Add => {
            let name = s.draft.trim()
            if name == "" { return }
            s.items.push(Item { name })
            s.draft = ""
            cmds.save("items", to_text(s))
        }
        .Tick(i) => {
            s.items[i].done = !s.items[i].done
            cmds.haptic(.Select)
            cmds.save("items", to_text(s))
        }
        .Remove(i) => {
            let _ = s.items.remove(i) catch { _ => Item { name: "" } }
            cmds.save("items", to_text(s))
        }
        .Loaded(text) => { s.items = from_text(text) }
```

`cmds` is for all that the phone shall do: here to save, and to tap softly against the finger. A `match` must name every message, so the messages of the next steps are in it already.

**You should see** a message over the phone when you save now: `to_text` and `from_text` do not exist yet. They come next.

## 8. Save it

What is saved is a text, and you decide what it looks like. Here it is one line for each thing:

```blood
/// One line for each thing: a sign that tells whether it is done, and its name.
fn to_text(s: State) -> str {
    let out = ""
    for item in s.items { out.push("${if item.done { "x" } else { "-" }}${item.name}\n") }
    out
}

fn from_text(text: str) -> Vec<Item> {
    let out: Vec<Item> = []
    for line in text.lines() {
        if line.len() > 1 { out.push(Item { name: line[1..line.len()].clone(), done: line.starts_with("x") }) }
    }
    out
}
```

At the beginning of `draw`, ask for what was saved. It runs once, when the app opens:

```blood
    v.call("load", "storage", "get", "[\"items\"]") { move r => .Loaded(r.body.clone()) }
```

**You should see** the message go away. The app looks as in step 6, because nothing draws the list yet.

## 9. Show the list

Below the field, still in the row, a button. `v.on_submit` belongs to the field before it: the key Done adds the thing too.

```blood
            v.on_submit(.Add)
            v.button("add", "Add", .Add, bone.Style { padding: 12.0, radius: 12.0, font_size: 17.0, background: GREEN, color: bone.WHITE, press_opacity: 0.7 })
```

Below that row, the list. It only makes the rows that are on the screen, so it may be long. 56 is the height of a row.

```blood
        v.list("items", s.items.len(), 56.0, bone.Style { flex: 1.0, padding_bottom: v.env.bottom + v.env.keyboard }) { mut v, i => row(s.items[i], i, mut v) }
```

And the row, as a function of its own at the end of the file:

```blood
fn row(item: Item, i: u64, mut v: bone.View<Msg>) {
    let remove = bone.RowAction<Msg> { label: "Delete", msg: .Remove(i), full: true, gone: true }
    v.swipe_row("row", bone.Style { flex: 1.0 }, [move remove], []) { mut v =>
        v.row("line", bone.Style { flex: 1.0, gap: 14.0, padding_x: 20.0, background: v.paper() }) { mut v =>
            v.on_press(.Tick(i))
            v.role(.Checkbox)
            v.checked(item.done)
            v.label(item.name)
            v.space("box", bone.Style { width: 22.0, height: 22.0, radius: 11.0, border_width: 2.0, border_color: GREEN, background: if item.done { GREEN } else { bone.CLEAR } })
            v.text("name", item.name, bone.Style { opacity: if item.done { 0.5 } else { 1.0 }, line: if item.done { .Through } else { .None }, ..bone.BODY })
        }
    }
}
```

`role`, `checked` and `label` are for people who hear the screen instead of seeing it.

**You should see** what you type go into the list when you press Add. Press a row to tick it off. Drag it to the left with the mouse, and Delete appears.

## 10. Test it

A test uses the app by itself and says whether all is as it should be. Put this into `app_tests.blood`:

```blood
test "what is typed comes into the list" {
    let t = bone.Test.open<State, Msg>(State {}, draw, on)
    t.type_text("page/new/draft", "Milk")
    t.tap("page/new/add")
    assert t.app.state.items.len() == 1
    assert t.app.state.items[0].name == "Milk"
    assert t.app.state.draft == ""
}
```

`page/new/draft` is the way to the field: its name, with those of the views around it. Run it in a second terminal, in the app's folder:

```sh
cd shopping
bone test
```

**You should see** a line that begins with `ok` and ends with `failed=0`. The first time takes a minute or two. It counts more than 200 tests, because those of Bone Native run too. `bone test -k "what is typed"` runs only yours.

If a step does not work, compare your file with [the finished one](../../examples/list/app.blood).

## 11. Can it work on real phones?

Press **Check** in the browser. It uses the app by itself on each of the phones, also with large letters and turned, and compiles it for both systems. **You should see** a list of the phones with what it found.

## Onto a phone

- **Android:** `bone setup --android` fetches what building needs, about 900 MB on Windows, or 1.2 GB when Java and Git are missing too. Then `bone build android` makes an `.apk` that you can copy onto a phone and open there.
- **iPhone, without a Mac:** GitHub builds it for you. [Without a Mac](without-a-mac.md) goes through it step by step.
- **iPhone, with a Mac:** `bone build ios` makes an app for the simulator. See [Building and publishing](building.md).

## Taking it away again

```sh
bone setup --off-path
```

Then delete the folder from step 2. Blood keeps what it has compiled in a folder of its own, `%LOCALAPPDATA%\blood` on Windows and `~/.cache/blood` elsewhere, which can go too. Your apps lie elsewhere and stay.

## What the first command does

It is [`tools/setup.ps1`](../../tools/setup.ps1) or [`tools/setup.sh`](../../tools/setup.sh), a short script that you can read before. It fetches a Python and the latest Bone Native, and starts `bone setup`, which looks for what is there already and fetches only the rest. Each file is compared with a checksum, and one that does not fit is not used. The list with all addresses and checksums is [`tools/setup.json`](../../tools/setup.json). For Bone Native itself it is the checksum that was published with the release.

If you have a clone of the repository, `bone setup` in it does the same. `bone setup --show` only says what it would do, `--to FOLDER` takes another folder, and `--yes` asks nothing. On Windows, Bone Native and your apps must be on the same drive.
