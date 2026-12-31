# Finding mistakes

## The code does not compile

Blood says what is wrong and where. Below that, `bone dev` and `bone test` add a line for the mistakes that nearly everybody makes at first:

```
[check] rejected type_mismatch: expected `f32`, found `u64` ..
  > app.blood, line 35: Sizes have a point: 12.0.
```

- **Begin at the top.** One forgotten bracket makes many messages. When the others only follow from it, the line says which one counts.
- Where Blood tells you what to write, nothing is added.

The usual ones:

| What you see | What to do |
|---|---|
| `expected f32, found u64` | `padding: 12.0`, not `12` |
| `expected 1 argument, got 0` at a `v.col` | `v.col("page", style) { mut v =>` |
| `no arm matches` | an arm in `on` for the new message |
| `missing field .. in app.State` | a value to begin with: `busy: bool = false` |
| `this parameter is a read borrow` in `draw` | `draw` shows, `on` changes |
| `use of moved value` | `.clone()` where it is given away first |
| `closure parameter 1 expects move` | `{ move r => .Loaded(r.body.clone()) }` |
| `cmds` is not bound | `cmds` is only in `on` |

## It compiles and does the wrong thing

- `bone dev` shows the app while you write, and its [inspector](developing.md) the state and the messages.
- `cmds.log("..")` in `on` writes into the phone's log, `dbg(x)` into the output of a test.
- Make a [test](tests.md) of it. `t.sketch()` gives the whole screen as a text.

## It stops

The reason has the file and the line. It is on the page under `bone dev`, and else in the [phone's log](building.md#when-the-app-stopped). From phones of other people it comes as a [report](after-launch.md).

Most often it is a place behind the end of a list. Ask before: `if i < s.items.len() { .. }`

## It is slow

```
bone slow
```

builds the app for this computer, presses whatever there is, and says what costs most, the worst first, with what to do:

```
1. "Shopping" has a v.every of 100 ms: 10 drawings in a second, with 611 views each time.
   For a clock 1000 is enough. What only moves belongs to `v.glide`, which draws nothing.

2. "Shopping": page makes all 300 of "row#" at each message, 610 views, also those that nobody sees.
   Use `v.list` when all rows have one height, else `v.feed`: they make only what is on the screen (docs/guide/lists.md).
```

It looks for long rows without a list, pages of very many views, a press that changes much of the page, drawings while nobody touches anything, slow calculations in `draw`, and pictures with far more dots than are shown. `--numbers` gives the numbers of every page.

An empty app is quick. Let yours begin with as much as somebody has after a year:

```blood
pub fn plenty() -> State {
    let s = State {}
    for i in 0u32..500u32 { s.items.push(Item { name: "Thing $i" }) }
    s
}
```

Only `bone slow` and your tests call it.

- **Believe the counts more than the times.** A computer is much faster than a phone, and laying out, painting and unpacking pictures happens only on the phone.
- Every question to the phone is answered with no, so what comes from the internet is not there. Put it into `plenty`.
- It presses each thing once, 400 times at the most, and says so when there was more.

What to do about each is in [Quick and light](speed.md) and [Lists](lists.md).
