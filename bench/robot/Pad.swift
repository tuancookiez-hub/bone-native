import XCTest

/// The tour on an iPad: turned, and in a window that is made smaller. Give it a fresh simulator: iPadOS remembers the window. Pictures come out in the order of their names.
final class Pad: XCTestCase {
    let app = XCUIApplication(bundleIdentifier: "app.tuandev.bonetour")
    var number = 0

    func keep(_ name: String) {
        number += 1
        let shot = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        shot.name = String(format: "pad%02d-%@", number, name); shot.lifetime = .keepAlways
        add(shot)
        // The first line of the tour says how large the app thinks it is.
        let line = app.staticTexts.containing(NSPredicate(format: "label CONTAINS ' x '")).firstMatch
        print("PAD", name, line.exists ? line.label : "-", "window", app.windows.firstMatch.frame)
    }

    func share(_ name: String) {
        app.buttons["Share"].tap()
        XCTAssert(app.cells["Copy"].waitForExistence(timeout: 20) || app.buttons["Copy"].firstMatch.exists, "the share sheet")
        sleep(2); keep(name)
        app.windows.firstMatch.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.04)).tap(); sleep(1)
        XCTAssertEqual(app.state, .runningForeground)
    }

    func testPad() {
        continueAfterFailure = true
        app.launchEnvironment = ["BONE_MUTE": "1"]
        XCUIDevice.shared.orientation = .portrait
        app.launch()
        XCTAssert(app.buttons["Share"].waitForExistence(timeout: 20))
        XCUIDevice.shared.orientation = .landscapeLeft; sleep(3); keep("side")
        app.buttons["Sheet"].tap(); sleep(2); keep("side-sheet")
        // Beside the sheet.
        app.windows.firstMatch.coordinate(withNormalizedOffset: CGVector(dx: 0.05, dy: 0.8)).tap(); sleep(1)
        XCTAssertFalse(app.buttons["Close"].exists, "the dark part beside the sheet closes it")
        share("side-share")
        app.buttons["Open a second page"].tap(); sleep(2); keep("side-page")
        app.buttons["Back"].tap(); sleep(1)
        XCUIDevice.shared.orientation = .portrait; sleep(3); keep("up")
        corner(dx: -330, dy: -500); keep("small")
        app.buttons["Open a second page"].tap(); sleep(2); keep("small-page")
        app.buttons["Back"].tap(); sleep(1)
        app.buttons["Sheet"].tap(); sleep(2); keep("small-sheet")
        if app.buttons["Close"].exists { app.buttons["Close"].tap(); sleep(1) }
        app.textFields.firstMatch.tap(); sleep(3); keep("small-keys")
        XCUIDevice.shared.orientation = .landscapeLeft; sleep(3); keep("small-side")
        app.terminate()
    }

    /// Pulls the lower right corner of the window.
    func corner(dx: CGFloat, dy: CGFloat) {
        let f = app.windows.firstMatch.frame
        let home = XCUIApplication(bundleIdentifier: "com.apple.springboard").coordinate(withNormalizedOffset: .zero)
        let from = home.withOffset(CGVector(dx: f.maxX - 6, dy: f.maxY - 6))
        from.press(forDuration: 0.2, thenDragTo: home.withOffset(CGVector(dx: f.maxX + dx, dy: f.maxY + dy)), withVelocity: 400, thenHoldForDuration: 0.3)
        sleep(3)
    }
}
