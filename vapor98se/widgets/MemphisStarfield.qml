pragma ComponentBehavior: Bound
import QtQuick

Item {
    id: field
    property int starCount: 100
    property int warpSpeed: 5
    property bool running: true

    readonly property real growth: Math.max(1.5, Math.min(8, Math.min(width, height) / 180))
    readonly property real speed: 0.055 + 0.032 * Math.max(0, Math.min(10, warpSpeed))
    clip: true

    Rectangle {
        anchors.fill: parent
        color: "black"
    }

    Repeater {
        id: stars
        model: Math.max(10, Math.min(200, field.starCount))

        delegate: Rectangle {
            // Normalized positions keep the entire viewport in play at 32:9.
            property real dx: 0
            property real dy: 0
            property real edge: 0
            property real depth: 1

            function spawn(initial: bool) {
                dx = (Math.random() - 0.5) * 0.48
                dy = (Math.random() - 0.5) * 0.48
                edge = Math.max(Math.abs(dx), Math.abs(dy), 0.0001)
                depth = initial ? edge + Math.random() * (1 - edge) : 1
            }

            Component.onCompleted: spawn(true)
            width: 1 + Math.floor((1 - depth) * (1 - depth) * field.growth)
            height: width
            x: Math.round(((1 + dx / depth) * field.width - width) / 2)
            y: Math.round(((1 + dy / depth) * field.height - height) / 2)
            color: "white"
            antialiasing: false
        }
    }

    // Move the eye forward at a constant rate. Perspective accelerates each
    // point naturally until its projection crosses the edge of the viewport.
    FrameAnimation {
        running: field.running && field.visible && field.width > 0 && field.height > 0
        onTriggered: {
            const step = Math.min(frameTime, 0.1) * field.speed
            for (let i = 0; i < stars.count; ++i) {
                const star = stars.itemAt(i)
                if (!star)
                    continue
                if (star.depth - step <= star.edge)
                    star.spawn(false)
                else
                    star.depth -= step
            }
        }
    }
}
