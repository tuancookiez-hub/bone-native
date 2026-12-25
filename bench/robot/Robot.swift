import XCTest

/// Taps, drags and times the apps like a person would. BONE_* values come from the shell as TEST_RUNNER_BONE_*.
final class Robot: XCTestCase {
    func app(_ id: String) -> XCUIApplication {
        let a = XCUIApplication(bundleIdentifier: id)
        a.launchEnvironment = ["BONE_MUTE": "1"]
        return a
    }

    func keep(_ name: String) {
        let shot = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        shot.name = name; shot.lifetime = .keepAlways
        add(shot)
    }

    func testTouch() {
        let a = app("app.tuandev.bonerain")
        a.launch()
        XCTAssertTrue(a.staticTexts["steady rain"].waitForExistence(timeout: 10))
        a.sliders.firstMatch.adjust(toNormalizedSliderPosition: 1)
        XCTAssertTrue(a.staticTexts["a storm"].waitForExistence(timeout: 5))
        a.buttons["Play"].tap()
        XCTAssertTrue(a.buttons["Pause"].waitForExistence(timeout: 5))
        a.buttons["30 min"].tap()
        sleep(1)
        keep("storm")
        a.buttons["Pause"].tap()
        XCTAssertTrue(a.buttons["Play"].waitForExistence(timeout: 5))
        a.sliders.firstMatch.adjust(toNormalizedSliderPosition: 0)
        XCTAssertTrue(a.staticTexts["a drizzle"].waitForExistence(timeout: 5))
        keep("drizzle")
    }

    func testHello() {
        let a = app("app.tuandev.bonehello")
        a.launch()
        XCTAssertTrue(a.buttons["One more"].waitForExistence(timeout: 10))
        a.buttons["One more"].tap()
        a.buttons["One more"].tap()
        XCTAssertTrue(a.staticTexts["2"].waitForExistence(timeout: 5))
    }

    /// Everything a bone app can do, touched once.
    func testTour() {
        let app = XCUIApplication(bundleIdentifier: "app.tuandev.bonetour")
        app.launch()
        func shot(_ name: String) {
            let a = XCTAttachment(screenshot: XCUIScreen.main.screenshot()); a.name = name; a.lifetime = .keepAlways; add(a)
        }
        func has(_ words: String) -> Bool { app.staticTexts.containing(NSPredicate(format: "label CONTAINS %@", words)).firstMatch.waitForExistence(timeout: 6) }
        XCTAssert(app.textFields.firstMatch.waitForExistence(timeout: 10))
        shot("tour1")
        app.textFields.firstMatch.tap(); app.textFields.firstMatch.typeText("Blood"); shot("tour2")
        XCTAssert(has("name Blood"), "typing")
        app.textFields.firstMatch.typeText("\n"); XCTAssert(has("sent Blood"), "return key")
        app.switches.firstMatch.tap(); XCTAssert(has("off"), "switch")
        app.buttons["Load"].tap(); XCTAssert(has("bytes"), "internet"); sleep(4); shot("tour3")
        XCTAssertFalse(has("status 0,"), "internet answer")
        app.buttons["Save"].tap()
        app.buttons["Ask"].tap(); sleep(1); shot("tour4"); app.alerts.buttons["Keep"].tap(); XCTAssert(has("keep"), "question")
        app.buttons["Sheet"].tap(); sleep(1); shot("tour5"); app.buttons["Close"].tap()
        app.buttons["Open a second page"].tap(); sleep(1); shot("tour6")
        app.swipeUp(velocity: .fast); app.swipeUp(velocity: .fast); sleep(1); shot("tour7")
        app.buttons["Back"].tap(); XCTAssert(app.buttons["Load"].waitForExistence(timeout: 5), "back")
        app.buttons["Share"].tap(); sleep(3); shot("tour8")
        app.terminate(); app.launch(); XCTAssert(has("saved: Blood"), "saved data")
    }

    func tour() -> XCUIApplication {
        let app = XCUIApplication(bundleIdentifier: "app.tuandev.bonetour")
        app.launch()
        XCTAssert(app.buttons["Lines of any height"].waitForExistence(timeout: 20))
        return app
    }

    /// Rows whose heights differ: no gaps, no jumps, and the end is the end.
    func testLines() {
        let app = tour()
        app.buttons["Lines of any height"].tap()
        func lines() -> [(Int, CGRect)] {
            app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Line ' AND label CONTAINS '. '")).allElementsBoundByIndex
                .compactMap { e in Int(e.label.dropFirst(5).prefix { $0 != "." }).map { ($0, e.frame) } }.sorted { $0.0 < $1.0 }
        }
        func inOrder(_ name: String) {
            let l = lines()
            XCTAssert(l.count > 5, name)
            for (a, b) in zip(l, l.dropFirst()) { XCTAssert(b.0 == a.0 + 1 && b.1.minY > a.1.maxY, "\(name): \(a) then \(b)") }
        }
        let first = app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Line 0.'")).firstMatch
        XCTAssert(first.waitForExistence(timeout: 5)); inOrder("start"); keep("lines1")
        app.buttons["Last"].tap(); sleep(1); inOrder("end"); keep("lines2")
        XCTAssertEqual(lines().last!.0, 399); XCTAssert(lines().last!.1.maxY < app.frame.maxY, "the last row is seen whole")
        app.buttons["Say"].tap(); sleep(1); XCTAssertEqual(lines().last!.0, 400)
        app.buttons["Line 200"].tap(); sleep(1); inOrder("middle"); keep("lines3")
        let bar = app.buttons["Last"].frame.maxY
        XCTAssertEqual(lines().first { $0.1.minY > bar }!.0, 200)
        for _ in 0..<5 { app.swipeDown(velocity: .fast) }
        sleep(1); inOrder("flung up")
        for _ in 0..<60 where !(first.exists && first.isHittable) { app.swipeDown(velocity: .fast) }
        sleep(1); inOrder("top"); keep("lines4")
        XCTAssert(first.frame.minY > bar && first.frame.minY < bar + 60, "the first row is at its place: \(first.frame) below \(bar)")
        app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Line 1.'")).firstMatch.press(forDuration: 1)
        XCTAssert(app.staticTexts["gone: 1"].waitForExistence(timeout: 3), "long press")
    }

    /// Notifications at once, later without the app, and daily. The app says what it heard.
    func testNotes() {
        let app = tour(), home = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        func down() { for _ in 0..<12 where !app.buttons["Take back"].isHittable { app.swipeUp() } }
        func heard(_ n: Int) -> Bool { app.staticTexts.matching(NSPredicate(format: "label BEGINSWITH 'news:' AND label CONTAINS %@", Array(repeating: "opened bone", count: n).joined(separator: ", "))).firstMatch.waitForExistence(timeout: 8) }
        func banner(_ words: String, _ time: Double) -> XCUIElement? {
            let b = home.descendants(matching: .any).matching(NSPredicate(format: "identifier BEGINSWITH 'NotificationShortLook' AND label CONTAINS %@", words)).firstMatch
            return b.waitForExistence(timeout: time) ? b : nil
        }
        down()
        let like = app.switches["Likes bones"]
        XCTAssert(like.exists, "our own switch is one"); XCTAssertEqual(like.value as? String, "0"); like.tap(); XCTAssertEqual(like.value as? String, "1")
        app.buttons["Notify"].tap()
        let allow = home.buttons["Allow"]; if allow.waitForExistence(timeout: 5) { keep("notes1"); allow.tap() }
        let now = banner("here at once", 8); XCTAssertNotNil(now, "at once"); keep("notes2"); now?.tap(); XCTAssert(heard(1), "tap while it runs")
        app.buttons["In 8 seconds"].tap(); app.terminate()
        let late = banner("waited", 20); XCTAssertNotNil(late, "without the app"); keep("notes3"); late?.tap()
        XCTAssert(app.wait(for: .runningForeground, timeout: 10)); down(); keep("notes4"); XCTAssert(heard(1), "the tap that started it")
        app.buttons["Daily"].tap(); XCUIDevice.shared.press(.home)
        XCTAssertNotNil(banner("Every day", 75), "daily")
    }
}
