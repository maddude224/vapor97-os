import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

ShellRoot {
    id: root
    readonly property var options: JSON.parse(Quickshell.env("V97_OPTIONS"))
    readonly property bool preview: Quickshell.env("V97_PREVIEW") === "1"
    readonly property string helper: Qt.resolvedUrl("saver_config.py").toString().replace(/^file:\/\//, "")
    property bool showing: preview
    property bool blanked: false

    function dismiss() {
        if (preview) {
            Qt.quit()
            return
        }
        showing = false
        if (blanked) {
            wake.running = true
            blanked = false
        }
    }

    IdleMonitor {
        id: idle
        enabled: !root.preview && root.options.mode === 1
        timeout: 60 * root.options.wait
        respectInhibitors: true
        onIsIdleChanged: {
            if (isIdle) {
                if (!launch.running) launch.running = true
            } else root.dismiss()
        }
    }
    Process {
        id: launch
        command: ["python3", "-B", root.helper, "start"]
        stdout: SplitParser {
            onRead: line => { if (line === "show" && idle.isIdle && !root.blanked) root.showing = true }
        }
    }
    IdleMonitor {
        id: power
        enabled: !root.preview && root.options.power > 0
        timeout: Math.max(1, 60 * root.options.power)
        respectInhibitors: true
        onIsIdleChanged: {
            if (isIdle) blank.running = true
            else root.dismiss()
        }
    }
    Process {
        id: blank
        command: ["python3", "-B", root.helper, "power"]
        stdout: SplitParser {
            onRead: line => {
                if (line !== "blank") return
                root.blanked = true
                root.showing = false
                if (!power.isIdle) root.dismiss()
            }
        }
    }
    Process {
        id: wake
        command: ["omarchy-system-wake"]
    }
    Variants {
        model: root.showing ? Quickshell.screens : []
        PanelWindow {
            required property var modelData
            screen: modelData
            anchors { top: true; bottom: true; left: true; right: true }
            exclusionMode: ExclusionMode.Ignore
            WlrLayershell.namespace: "memphis-starfield"
            WlrLayershell.layer: WlrLayer.Overlay
            WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
            color: "black"

            MemphisStarfield {
                anchors.fill: parent
                starCount: root.options.stars
                warpSpeed: root.options.speed
                focus: true
                Keys.onPressed: event => { event.accepted = true; root.dismiss() }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.BlankCursor
                    acceptedButtons: Qt.AllButtons
                    hoverEnabled: true
                    property point origin: Qt.point(-1, -1)
                    onEntered: origin = Qt.point(mouseX, mouseY)
                    onPositionChanged: mouse => {
                        if (origin.x >= 0 && (Math.abs(mouse.x-origin.x) > 1 || Math.abs(mouse.y-origin.y) > 1))
                            root.dismiss()
                        else if (origin.x < 0) origin = Qt.point(mouse.x,mouse.y)
                    }
                    onPressed: root.dismiss()
                    onWheel: root.dismiss()
                }
            }
        }
    }
}
