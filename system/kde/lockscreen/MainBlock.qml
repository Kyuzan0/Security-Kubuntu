/*
    SPDX-FileCopyrightText: 2016 David Edmundson <davidedmundson@kde.org>

    SPDX-License-Identifier: LGPL-2.0-or-later
*/

import QtQuick 2.15
import QtQuick.Layouts 1.15

import org.kde.plasma.core 2.0 as PlasmaCore
import org.kde.plasma.components 3.0 as PlasmaComponents3
import org.kde.plasma.extras 2.0 as PlasmaExtras

import "../components"

SessionManagementScreen {
    id: mainBlockRoot

    readonly property alias mainPasswordBox: passwordBox
    property bool lockScreenUiVisible: false
    property alias showPassword: passwordBox.showPassword
    property bool biometricEnabled: true
    property bool touchIdEnabled: true
    property bool faceIdEnabled: true
    property string biometricMode: ""

    // the y position that should be ensured visible when the on screen keyboard is visible
    property int visibleBoundary: mapFromItem(loginButton, 0, 0).y
    onHeightChanged: visibleBoundary = mapFromItem(loginButton, 0, 0).y + loginButton.height + PlasmaCore.Units.smallSpacing

    signal passwordResult(string password)
    signal fingerprintRequested()
    signal faceRequested()

    onUserSelected: {
        const nextControl = (passwordBox.visible ? passwordBox : loginButton);
        nextControl.forceActiveFocus(Qt.TabFocusReason);
    }

    function startLogin() {
        const password = passwordBox.text
        if (!password.length) {
            passwordBox.forceActiveFocus()
            return
        }

        loginButton.forceActiveFocus();
        passwordResult(password);
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 6

        PlasmaExtras.PasswordField {
            id: passwordBox
            font.pointSize: PlasmaCore.Theme.defaultFont.pointSize + 1
            Layout.fillWidth: true
            Layout.preferredHeight: 36
            leftPadding: 14
            rightPadding: 14
            color: "white"
            placeholderTextColor: Qt.rgba(1, 1, 1, 0.72)

            background: Rectangle {
                radius: height / 2
                color: Qt.rgba(1, 1, 1, 0.22)
                border.color: passwordBox.activeFocus ? Qt.rgba(1, 1, 1, 0.70) : Qt.rgba(1, 1, 1, 0.38)
                border.width: 1
            }

            placeholderText: i18nd("plasma_lookandfeel_org.kde.lookandfeel", "Enter Password")
            focus: true
            enabled: !authenticator.graceLocked
            cursorVisible: visible

            onAccepted: {
                if (lockScreenUiVisible) {
                    startLogin();
                }
            }

            Keys.onPressed: {
                if (event.key == Qt.Key_Left && !text) {
                    userList.decrementCurrentIndex();
                    event.accepted = true
                }
                if (event.key == Qt.Key_Right && !text) {
                    userList.incrementCurrentIndex();
                    event.accepted = true
                }
            }

            Connections {
                target: root
                function onClearPassword() {
                    passwordBox.forceActiveFocus()
                    passwordBox.text = "";
                }
            }
        }

        PlasmaComponents3.Button {
            id: loginButton
            Accessible.name: i18nd("plasma_lookandfeel_org.kde.lookandfeel", "Unlock")
            Layout.preferredHeight: 36
            Layout.preferredWidth: 36
            visible: passwordBox.text.length > 0

            icon.name: LayoutMirroring.enabled ? "go-previous" : "go-next"
            icon.color: "white"

            background: Rectangle {
                radius: height / 2
                color: loginButton.down ? Qt.rgba(1, 1, 1, 0.44) : (loginButton.hovered ? Qt.rgba(1, 1, 1, 0.34) : Qt.rgba(1, 1, 1, 0.22))
                border.color: Qt.rgba(1, 1, 1, 0.38)
                border.width: 1
            }

            onClicked: startLogin()
            Keys.onEnterPressed: clicked()
            Keys.onReturnPressed: clicked()
        }
    }

    Text {
        Layout.alignment: Qt.AlignHCenter
        Layout.topMargin: 2
        font.pointSize: Math.max(8, mainBlockRoot.fontSize - 2)
        color: Qt.rgba(1, 1, 1, 0.82)
        horizontalAlignment: Text.AlignHCenter
        visible: text.length > 0
        text: {
            if (mainBlockRoot.biometricMode === "fingerprint") {
                return qsTr("Touch sensor to unlock…")
            }
            if (mainBlockRoot.biometricMode === "face") {
                return qsTr("Look at the camera…")
            }
            if (mainBlockRoot.touchIdEnabled && mainBlockRoot.faceIdEnabled) {
                return qsTr("Touch ID, Face ID, or Enter Password")
            }
            if (mainBlockRoot.touchIdEnabled) {
                return qsTr("Touch ID or Enter Password")
            }
            if (mainBlockRoot.faceIdEnabled) {
                return qsTr("Face ID or Enter Password")
            }
            return ""
        }
    }

    RowLayout {
        Layout.alignment: Qt.AlignHCenter
        Layout.topMargin: PlasmaCore.Units.smallSpacing
        spacing: 10
        visible: mainBlockRoot.touchIdEnabled || mainBlockRoot.faceIdEnabled

        Rectangle {
            id: touchIdPill
            visible: mainBlockRoot.touchIdEnabled
            property bool hovered: touchIdMouse.containsMouse
            property bool pressed: touchIdMouse.containsPress
            property bool active: mainBlockRoot.biometricMode === "fingerprint"

            implicitWidth: touchIdRow.implicitWidth + 24
            height: 32
            radius: 16
            opacity: enabled ? 1.0 : 0.55
            enabled: mainBlockRoot.biometricEnabled && !authenticator.graceLocked
            activeFocusOnTab: true
            color: active
                   ? Qt.rgba(1, 1, 1, 0.34)
                   : (pressed ? Qt.rgba(1, 1, 1, 0.30) : (hovered ? Qt.rgba(1, 1, 1, 0.25) : Qt.rgba(1, 1, 1, 0.16)))
            border.width: 1
            border.color: active || activeFocus ? Qt.rgba(1, 1, 1, 0.72) : Qt.rgba(1, 1, 1, 0.34)

            Behavior on color {
                ColorAnimation { duration: 120 }
            }

            RowLayout {
                id: touchIdRow
                anchors.centerIn: parent
                spacing: 6

                PlasmaCore.IconItem {
                    Layout.preferredWidth: 16
                    Layout.preferredHeight: 16
                    source: "fingerprint"
                    colorGroup: PlasmaCore.Theme.ComplementaryColorGroup
                }

                Text {
                    text: touchIdPill.active ? qsTr("Scanning…") : qsTr("Touch ID")
                    color: "white"
                    font.pointSize: Math.max(8, mainBlockRoot.fontSize - 1)
                }
            }

            MouseArea {
                id: touchIdMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: mainBlockRoot.fingerprintRequested()
            }

            Keys.onReturnPressed: mainBlockRoot.fingerprintRequested()
            Keys.onEnterPressed: mainBlockRoot.fingerprintRequested()
            Keys.onSpacePressed: mainBlockRoot.fingerprintRequested()
        }

        Rectangle {
            id: faceIdPill
            visible: mainBlockRoot.faceIdEnabled
            property bool hovered: faceIdMouse.containsMouse
            property bool pressed: faceIdMouse.containsPress
            property bool active: mainBlockRoot.biometricMode === "face"

            implicitWidth: faceIdRow.implicitWidth + 24
            height: 32
            radius: 16
            opacity: enabled ? 1.0 : 0.55
            enabled: mainBlockRoot.biometricEnabled && !authenticator.graceLocked
            activeFocusOnTab: true
            color: active
                   ? Qt.rgba(1, 1, 1, 0.34)
                   : (pressed ? Qt.rgba(1, 1, 1, 0.30) : (hovered ? Qt.rgba(1, 1, 1, 0.25) : Qt.rgba(1, 1, 1, 0.16)))
            border.width: 1
            border.color: active || activeFocus ? Qt.rgba(1, 1, 1, 0.72) : Qt.rgba(1, 1, 1, 0.34)

            Behavior on color {
                ColorAnimation { duration: 120 }
            }

            RowLayout {
                id: faceIdRow
                anchors.centerIn: parent
                spacing: 6

                PlasmaCore.IconItem {
                    Layout.preferredWidth: 16
                    Layout.preferredHeight: 16
                    source: Qt.resolvedUrl("../assets/lockscreen/face-scan.svg")
                    colorGroup: PlasmaCore.Theme.ComplementaryColorGroup
                }

                Text {
                    text: faceIdPill.active ? qsTr("Scanning…") : qsTr("Face ID")
                    color: "white"
                    font.pointSize: Math.max(8, mainBlockRoot.fontSize - 1)
                }
            }

            MouseArea {
                id: faceIdMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: mainBlockRoot.faceRequested()
            }

            Keys.onReturnPressed: mainBlockRoot.faceRequested()
            Keys.onEnterPressed: mainBlockRoot.faceRequested()
            Keys.onSpacePressed: mainBlockRoot.faceRequested()
        }
    }
}
