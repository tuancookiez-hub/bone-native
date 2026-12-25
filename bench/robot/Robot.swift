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

    /// The sleep app, slowly enough for a film.
    func testSleep() {
        let a = XCUIApplication(bundleIdentifier: "app.tuandev.dozewave")
        a.launch()
        XCTAssertTrue(a.buttons["Rain"].waitForExistence(timeout: 20)); sleep(2)
        a.buttons["Rain"].tap(); sleep(1)
        XCTAssertTrue(a.buttons["Pause"].waitForExistence(timeout: 5))
        a.buttons["Fire"].tap(); sleep(1); a.buttons["Night"].tap(); sleep(1)
        a.sliders.element(boundBy: 0).adjust(toNormalizedSliderPosition: 0.9); sleep(1)
        a.buttons["Seaside"].tap(); sleep(2)
        a.buttons.containing(NSPredicate(format: "label CONTAINS 'Sleep timer'")).firstMatch.tap(); sleep(2)
        a.buttons["30 min"].tap(); sleep(3)
        keep("sleep")
        a.buttons["Pause"].tap(); XCTAssertTrue(a.buttons["Play"].waitForExistence(timeout: 5))
    }
}
