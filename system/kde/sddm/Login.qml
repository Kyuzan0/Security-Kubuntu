import "components"

import QtQuick 2.15
import QtQuick.Layouts 1.15
import QtQuick.Controls.Styles 1.4

import org.kde.plasma.core 2.0 as PlasmaCore
import org.kde.plasma.components 2.0 as PlasmaComponents

SessionManagementScreen {
    id: loginScreen

    property bool checkingBiometrics: false
    property string biometricMode: ""
    property string loginUsername: showUsernamePrompt ? userNameInput.text : userList.selectedUser
    property bool showUsernamePrompt: !showUserList
    property int usernameFontSize
    property string usernameFontColor
    property string lastUserName
    property bool hidePasswordRevealIcon: config.HidePasswordRevealIcon == "false"
    property bool touchIdEnabled: config.TouchIdEnabled !== "false" && config.TouchIdEnabled !== false
    property bool faceIdEnabled: config.FaceIdEnabled !== "false" && config.FaceIdEnabled !== false
    property int visibleBoundary: mapFromItem(passwordBox, 0, 0).y
    onHeightChanged: visibleBoundary = mapFromItem(passwordBox, 0, 0).y + passwordBox.height + PlasmaCore.Units.smallSpacing

    readonly property alias mainPasswordBox: passwordBox

    signal loginRequest(string username, string password)

    onShowUsernamePromptChanged: {
        if (!showUsernamePrompt) {
            lastUserName = ""
        }
    }

    function startLogin(mode) {
        if (checkingBiometrics || !loginUsername) {
            return;
        }
        if (mode === "face" && !faceIdEnabled) {
            return;
        }
        if (mode === "fingerprint" && !touchIdEnabled) {
            return;
        }

        var password = "";
        if (mode === "face") {
            password = "__BIOMETRIC_FACE__";
            biometricMode = "face";
            biometricFallbackTimer.interval = 12000;
        } else if (mode === "fingerprint") {
            password = "";
            biometricMode = "fingerprint";
            biometricFallbackTimer.interval = 45000;
        } else if (passwordBox.text.length === 0) {
            if (touchIdEnabled) {
                password = "";
                biometricMode = "fingerprint";
                biometricFallbackTimer.interval = 45000;
            } else if (faceIdEnabled) {
                password = "__BIOMETRIC_FACE__";
                biometricMode = "face";
                biometricFallbackTimer.interval = 12000;
            } else {
                passwordBox.forceActiveFocus();
                return;
            }
        } else {
            password = passwordBox.text;
            biometricMode = "";
        }

        checkingBiometrics = (biometricMode === "face" || biometricMode === "fingerprint");
        if (checkingBiometrics) {
            passwordBox.text = "";
            biometricFallbackTimer.restart();
        } else {
            biometricFallbackTimer.stop();
            passwordBox.forceActiveFocus();
        }
        loginRequest(loginUsername, password);
    }

    PlasmaComponents.TextField {
        id: userNameInput
        Layout.fillWidth: true
        Layout.preferredHeight: 36
        font.pointSize: fontSize
        font.family: config.Font || "Noto Sans"
        text: lastUserName
        visible: showUsernamePrompt
        focus: showUsernamePrompt && !lastUserName
        placeholderText: i18nd("plasma_lookandfeel_org.kde.lookandfeel", "Username")

        style: TextFieldStyle {
            textColor: "white"
            placeholderTextColor: Qt.rgba(1, 1, 1, 0.72)
            padding {
                left: 16
                right: 16
            }
            background: Rectangle {
                radius: height / 2
                color: Qt.rgba(1, 1, 1, 0.22)
                border.color: userNameInput.activeFocus ? Qt.rgba(1, 1, 1, 0.7) : Qt.rgba(1, 1, 1, 0.38)
                border.width: 1
            }
        }
    }

    PlasmaComponents.TextField {
        id: passwordBox
        Layout.fillWidth: true
        Layout.preferredHeight: 36
        font.pointSize: fontSize
        font.family: config.Font || "Noto Sans"
        placeholderText: config.PasswordFieldPlaceholderText || i18nd("plasma_lookandfeel_org.kde.lookandfeel", "Enter Password")
        focus: !showUsernamePrompt || lastUserName
        echoMode: TextInput.Password
        readOnly: loginScreen.checkingBiometrics
        revealPasswordButtonShown: hidePasswordRevealIcon
        onAccepted: startLogin("password")

        style: TextFieldStyle {
            textColor: "white"
            placeholderTextColor: Qt.rgba(1, 1, 1, 0.72)
            passwordCharacter: config.PasswordFieldCharacter || "●"
            padding {
                left: 16
                right: 36
            }
            background: Rectangle {
                radius: height / 2
                color: Qt.rgba(1, 1, 1, 0.22)
                border.color: passwordBox.activeFocus ? Qt.rgba(1, 1, 1, 0.7) : Qt.rgba(1, 1, 1, 0.38)
                border.width: 1
            }
        }

        Keys.onEscapePressed: {
            mainStack.currentItem.forceActiveFocus();
        }

        Keys.onPressed: {
            if (event.key === Qt.Key_Left && !text) {
                userList.decrementCurrentIndex();
                event.accepted = true;
            }
            if (event.key === Qt.Key_Right && !text) {
                userList.incrementCurrentIndex();
                event.accepted = true;
            }
        }

        Connections {
            target: sddm
            function onLoginFailed() {
                biometricFallbackTimer.stop()
                loginScreen.checkingBiometrics = false
                loginScreen.biometricMode = ""
                passwordBox.selectAll()
                passwordBox.forceActiveFocus()
            }
        }

        Timer {
            id: biometricFallbackTimer
            interval: 45000
            repeat: false
            onTriggered: {
                loginScreen.checkingBiometrics = false
                loginScreen.biometricMode = ""
                passwordBox.forceActiveFocus()
            }
        }

        Image {
            id: loginButton
            source: "assets/login.svgz"
            smooth: true
            width: 24
            height: 24
            sourceSize: Qt.size(24, 24)
            anchors {
                right: parent.right
                rightMargin: 6
                verticalCenter: parent.verticalCenter
            }
            visible: opacity > 0
            opacity: passwordBox.text.length > 0 && !loginScreen.checkingBiometrics ? 0.9 : 0

            Behavior on opacity {
                NumberAnimation {
                    duration: 120
                }
            }

            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: loginScreen.startLogin("password")
            }
        }
    }

    Text {
        Layout.alignment: Qt.AlignHCenter
        Layout.topMargin: 2
        font.pointSize: Math.max(8, loginScreen.fontSize - 2)
        font.family: config.Font || "Noto Sans"
        color: Qt.rgba(1, 1, 1, 0.82)
        horizontalAlignment: Text.AlignHCenter
        visible: text.length > 0
        text: {
            if (loginScreen.biometricMode === "fingerprint") {
                return qsTr("Touch sensor to unlock…")
            }
            if (loginScreen.biometricMode === "face") {
                return qsTr("Look at the camera…")
            }
            if (loginScreen.touchIdEnabled && loginScreen.faceIdEnabled) {
                return qsTr("Touch ID, Face ID, or Enter Password")
            }
            if (loginScreen.touchIdEnabled) {
                return qsTr("Touch ID or Enter Password")
            }
            if (loginScreen.faceIdEnabled) {
                return qsTr("Face ID or Enter Password")
            }
            return ""
        }
    }

    RowLayout {
        Layout.alignment: Qt.AlignHCenter
        Layout.topMargin: PlasmaCore.Units.smallSpacing
        spacing: 10
        visible: loginScreen.touchIdEnabled || loginScreen.faceIdEnabled

        Rectangle {
            id: touchIdPill
            visible: loginScreen.touchIdEnabled
            property bool hovered: touchIdMouse.containsMouse
            property bool pressed: touchIdMouse.containsPress
            property bool active: loginScreen.biometricMode === "fingerprint"

            implicitWidth: touchIdRow.implicitWidth + 24
            height: 32
            radius: 16
            opacity: enabled ? 1.0 : 0.55
            enabled: !loginScreen.checkingBiometrics && loginScreen.loginUsername.length > 0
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
                    font.pointSize: Math.max(8, loginScreen.fontSize - 1)
                    font.family: config.Font || "Noto Sans"
                }
            }

            MouseArea {
                id: touchIdMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: loginScreen.startLogin("fingerprint")
            }

            Keys.onReturnPressed: loginScreen.startLogin("fingerprint")
            Keys.onEnterPressed: loginScreen.startLogin("fingerprint")
            Keys.onSpacePressed: loginScreen.startLogin("fingerprint")
        }

        Rectangle {
            id: faceIdPill
            visible: loginScreen.faceIdEnabled
            property bool hovered: faceIdMouse.containsMouse
            property bool pressed: faceIdMouse.containsPress
            property bool active: loginScreen.biometricMode === "face"

            implicitWidth: faceIdRow.implicitWidth + 24
            height: 32
            radius: 16
            opacity: enabled ? 1.0 : 0.55
            enabled: !loginScreen.checkingBiometrics && loginScreen.loginUsername.length > 0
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
                    source: Qt.resolvedUrl("assets/face-scan.svg")
                    colorGroup: PlasmaCore.Theme.ComplementaryColorGroup
                }

                Text {
                    text: faceIdPill.active ? qsTr("Scanning…") : qsTr("Face ID")
                    color: "white"
                    font.pointSize: Math.max(8, loginScreen.fontSize - 1)
                    font.family: config.Font || "Noto Sans"
                }
            }

            MouseArea {
                id: faceIdMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: loginScreen.startLogin("face")
            }

            Keys.onReturnPressed: loginScreen.startLogin("face")
            Keys.onEnterPressed: loginScreen.startLogin("face")
            Keys.onSpacePressed: loginScreen.startLogin("face")
        }
    }
}
