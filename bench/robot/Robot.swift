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
}
