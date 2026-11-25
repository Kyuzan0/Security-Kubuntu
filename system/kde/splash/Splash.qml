import QtQuick 2.15
import QtGraphicalEffects 1.15

Rectangle {
    id: root
    color: "#000000"

    property int stage: 0
    property bool introStarted: false

    onStageChanged: {
        if (stage >= 1 && !introStarted) {
            introStarted = true
            introAnimation.running = true
        }
    }

    Image {
        id: bgImage
        anchors.fill: parent
        fillMode: Image.PreserveAspectCrop
        asynchronous: false
        cache: true
        visible: false
        source: "file:///usr/share/sddm/themes/WhiteSur-dark/background.jpeg"

        onStatusChanged: {
            if (status === Image.Error && source.toString() !== Qt.resolvedUrl("images/background.png").toString()) {
                source = "images/background.png"
            }
        }
    }

    FastBlur {
        anchors.fill: parent
        source: bgImage
        radius: 48
        transparentBorder: false
    }

    Rectangle {
        anchors.fill: parent
        color: Qt.rgba(0, 0, 0, 0.24)
    }

    TextMetrics {
        id: units
        text: "M"
        property int gridUnit: Math.max(16, Math.round(boundingRect.height))
    }

    Item {
        id: content
        anchors.fill: parent
        opacity: 0

        Item {
            id: logoBox
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.verticalCenter: parent.verticalCenter
            anchors.verticalCenterOffset: -Math.round(units.gridUnit * 1.2)
            width: Math.round(units.gridUnit * 18)
            height: width

            Image {
                id: logo
                anchors.fill: parent
                source: "images/logo.svg"
                fillMode: Image.PreserveAspectFit
                sourceSize.width: width * 2
                sourceSize.height: height * 2
                smooth: true
                visible: false
            }

            DropShadow {
                anchors.fill: logo
                source: logo
                horizontalOffset: 0
                verticalOffset: 4
                radius: 14
                samples: 29
                color: Qt.rgba(0, 0, 0, 0.35)
            }
        }

        Rectangle {
            id: progressTrack
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: logoBox.bottom
            anchors.topMargin: -Math.round(logoBox.height * 0.20)
            width: Math.max(200, Math.min(Math.round(root.width * 0.16), 230))
            height: 5
            radius: 2.5
            color: Qt.rgba(1, 1, 1, 0.22)
            clip: true

            Rectangle {
                id: progressFill
                anchors.left: parent.left
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                radius: parent.radius
                color: "#ffffff"
                width: parent.width * Math.min(1.0, Math.max(0.14, root.stage / 6.0))

                Behavior on width {
                    NumberAnimation {
                        duration: 420
                        easing.type: Easing.OutCubic
                    }
                }
            }
        }
    }

    OpacityAnimator {
        id: introAnimation
        running: false
        target: content
        from: 0
        to: 1
        duration: 450
        easing.type: Easing.OutCubic
    }
}
