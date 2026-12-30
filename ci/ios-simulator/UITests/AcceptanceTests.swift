import CryptoKit
import Foundation
import XCTest

final class AcceptanceTests: XCTestCase {
    private func press(_ button: XCUIElement, count: Int) throws {
        XCTAssertTrue(button.waitForExistence(timeout: 30))
        for _ in 0..<count {
            for _ in 0..<12 {
                if button.isHittable { break }
                let app = XCUIApplication()
                if button.frame.midY < app.frame.midY {
                    app.swipeDown()
                } else {
                    app.swipeUp()
                }
            }
            XCTAssertTrue(button.isHittable)
            button.press(forDuration: 0.18)
        }
    }

    private func verify(_ text: XCUIElement, _ value: String) {
        let expected = NSPredicate(format: "exists == true AND label == %@", value)
        let matched = XCTNSPredicateExpectation(predicate: expected, object: text)
        XCTAssertEqual(XCTWaiter.wait(for: [matched], timeout: 30), .completed)
    }

    private func trace(_ app: XCUIApplication, _ path: String, _ step: String, _ index: Int, _ ids: [String]) throws {
        let values = Dictionary(uniqueKeysWithValues: ids.map { ($0, app.staticTexts[$0].label) })
        let reading: [String: Any] = ["case": path, "step": step, "index": index, "values": values]
        let data = try JSONSerialization.data(withJSONObject: reading, options: [.sortedKeys])
        print("HF_TOUCH " + String(decoding: data, as: UTF8.self))
    }

    private func record(_ app: XCUIApplication, _ path: String, _ step: String, _ ids: [String]) throws {
        let values = Dictionary(uniqueKeysWithValues: ids.map { ($0, app.staticTexts[$0].label) })
        let pixels = XCUIScreen.main.screenshot().pngRepresentation
        let sha = SHA256.hash(data: pixels).map { String(format: "%02x", $0) }.joined()
        let observed: [String: Any] = ["path": path, "step": step, "values": values, "pngSha256": sha]
        let data = try JSONSerialization.data(withJSONObject: observed, options: [.sortedKeys])
        for (ext, uti, payload) in [("png", "public.png", pixels), ("json", "public.json", data)] {
            let attachment = XCTAttachment(data: payload, uniformTypeIdentifier: uti)
            attachment.name = "HF-" + path + "-" + step + "." + ext
            attachment.lifetime = .keepAlways
            add(attachment)
        }
    }

    func testFrozenRequirements() throws {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launch()
        XCTAssertTrue(app.wait(for: .runningForeground, timeout: 45))
        verify(app.staticTexts["remaining"], "还差 12 件")
        try record(app, "testFrozenRequirements", "empty", ["remaining"])
        for i in 1...2 {
            try press(app.buttons["addPair"], count: 1)
            try trace(app, "testFrozenRequirements", "addFour", i, ["remaining"])
        }
        verify(app.staticTexts["remaining"], "还差 8 件")
        try record(app, "testFrozenRequirements", "addFour", ["remaining"])
        app.terminate()
        XCTAssertTrue(app.wait(for: .notRunning, timeout: 30))
        app.launch()
        XCTAssertTrue(app.wait(for: .runningForeground, timeout: 45))
        verify(app.staticTexts["remaining"], "还差 8 件")
        try record(app, "testFrozenRequirements", "resume", ["remaining"])
        try press(app.buttons["takePair"], count: 1)
        verify(app.staticTexts["remaining"], "还差 10 件")
        try record(app, "testFrozenRequirements", "takeTwo", ["remaining"])
        try press(app.buttons["clear"], count: 1)
        verify(app.staticTexts["remaining"], "还差 12 件")
        try record(app, "testFrozenRequirements", "reset", ["remaining"])
    }

    func testIndependentPath() throws {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launch()
        XCTAssertTrue(app.wait(for: .runningForeground, timeout: 45))
        try press(app.buttons["clear"], count: 1)
        verify(app.staticTexts["remaining"], "还差 12 件")
        try record(app, "testIndependentPath", "startEmpty", ["remaining"])
        try press(app.buttons["takePair"], count: 1)
        verify(app.staticTexts["remaining"], "还差 12 件")
        try record(app, "testIndependentPath", "takeFromEmpty", ["remaining"])
        for i in 1...6 {
            try press(app.buttons["addPair"], count: 1)
            try trace(app, "testIndependentPath", "fillExactly", i, ["remaining"])
        }
        verify(app.staticTexts["remaining"], "还差 0 件")
        try record(app, "testIndependentPath", "fillExactly", ["remaining"])
        try press(app.buttons["addPair"], count: 1)
        verify(app.staticTexts["remaining"], "还差 0 件")
        try record(app, "testIndependentPath", "addWhenFull", ["remaining"])
        try press(app.buttons["takePair"], count: 1)
        verify(app.staticTexts["remaining"], "还差 2 件")
        try record(app, "testIndependentPath", "makeRoom", ["remaining"])
        app.terminate()
        XCTAssertTrue(app.wait(for: .notRunning, timeout: 30))
        app.launch()
        XCTAssertTrue(app.wait(for: .runningForeground, timeout: 45))
        verify(app.staticTexts["remaining"], "还差 2 件")
        try record(app, "testIndependentPath", "keepTen", ["remaining"])
        try press(app.buttons["clear"], count: 1)
        verify(app.staticTexts["remaining"], "还差 12 件")
        try record(app, "testIndependentPath", "emptyAgain", ["remaining"])
    }
}
