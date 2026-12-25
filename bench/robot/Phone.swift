import XCTest

/// What makes the tour at home on an iPhone: pull to refresh, turning, swiping back.
final class Phone: XCTestCase {
    func testPhone() {
        let app = XCUIApplication(bundleIdentifier: "app.tuandev.bonetour")
        XCUIDevice.shared.orientation = .portrait
        app.launch()
        func shot(_ name: String) {
            let a = XCTAttachment(screenshot: XCUIScreen.main.screenshot()); a.name = name; a.lifetime = .keepAlways; add(a)
        }
        func has(_ words: String) -> Bool { app.staticTexts.containing(NSPredicate(format: "label CONTAINS %@", words)).firstMatch.waitForExistence(timeout: 6) }
        let open = app.buttons["Open a second page"]
        XCTAssert(open.waitForExistence(timeout: 20))
        XCTAssert(has("pulled 0 times"))
        shot("phone1")
        // The finger begins on a button: the page is pulled, and the button is not pressed.
        let from = open.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5))
        from.press(forDuration: 0.05, thenDragTo: from.withOffset(CGVector(dx: 0, dy: 420)))
        shot("phone2")
        XCTAssert(has("pulled 1 times"), "pull"); XCTAssert(open.exists, "still the first page")
        app.buttons["Pressed 0"].tap(); XCTAssert(app.buttons["Pressed 1"].waitForExistence(timeout: 5), "press after the pull")
        let now = Calendar.current.dateComponents([.hour], from: Date())
        XCTAssert(has(String(format: "%02d:", now.hour!)), "local time")
        open.tap(); XCTAssert(has("Bone number 3"), "second page"); sleep(1)
        let edge = app.coordinate(withNormalizedOffset: CGVector(dx: 0, dy: 0.5))
        edge.press(forDuration: 0.05, thenDragTo: edge.withOffset(CGVector(dx: 260, dy: 0)))
        XCTAssert(open.waitForExistence(timeout: 5), "swipe back"); sleep(1)
        XCUIDevice.shared.orientation = .landscapeLeft; sleep(2); shot("phone3")
        XCTAssert(has("874 x 402"), "turned")
        XCUIDevice.shared.orientation = .portrait; sleep(2)
        XCTAssert(has("402 x 874"), "upright")
        XCUIDevice.shared.press(.home); sleep(6); app.activate()
        XCTAssert(has("pulled 1 times"), "back from the background")
        app.buttons["Load"].tap(); XCTAssert(has("bytes"), "internet after that"); sleep(4)
        XCTAssertFalse(has("status 0,"), "internet answer")
        shot("phone4")
    }

    /// Run with a dark theme and large letters.
    func testLooks() {
        let app = XCUIApplication(bundleIdentifier: "app.tuandev.bonetour")
        app.activate()
        XCTAssert(app.staticTexts.containing(NSPredicate(format: "label CONTAINS 'dark' AND NOT label CONTAINS '100%'")).firstMatch.waitForExistence(timeout: 8), "dark and large")
        let a = XCTAttachment(screenshot: XCUIScreen.main.screenshot()); a.name = "phone5"; a.lifetime = .keepAlways; add(a)
    }
}
