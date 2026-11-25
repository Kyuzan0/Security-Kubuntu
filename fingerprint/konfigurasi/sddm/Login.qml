import "components"

import QtQuick 2.0
import QtQuick.Layouts 1.2
import QtQuick.Controls.Styles 1.4

import org.kde.plasma.core 2.0 as PlasmaCore
import org.kde.plasma.components 2.0 as PlasmaComponents

SessionManagementScreen {
    id: loginScreen

    property bool checkingBiometrics: false
    property string loginUsername: showUsernamePrompt ? userNameInput.text : userList.selectedUser
    property bool showUsernamePrompt: !showUserList
    property int usernameFontSize
    property string usernameFontColor
    property string lastUserName
    property bool passwordFieldOutlined: config.PasswordFieldOutlined == "true"
    property bool hidePasswordRevealIcon: config.HidePasswordRevealIcon == "false"
    property int visibleBoundary: mapFromItem(loginButton, 0, 0).y
    onHeightChanged: visibleBoundary = mapFromItem(loginButton, 0, 0).y + loginButton.height + units.smallSpacing

    readonly property alias mainPasswordBox: passwordBox

    signal loginRequest(string username, string password)

    onShowUsernamePromptChanged: {
        if (!showUsernamePrompt) {
            lastUserName = ""
        }
    }

    /*
    * Login has been requested with the following username and password
    * If username field is visible, it will be taken from that, otherwise from the "name" property of the currentIndex
    */
    function startLogin(useBiometrics) {
        if (checkingBiometrics || !loginUsername) {
            return;
        }

        const password = useBiometrics ? "" : passwordBox.text;
        checkingBiometrics = password.length === 0;
        if (checkingBiometrics) {
            passwordBox.text = "";
            biometricFallbackTimer.restart();
        } else {
            biometricFallbackTimer.stop();
            loginButton.forceActiveFocus();
        }
        loginRequest(loginUsername, password);
    }

    PlasmaComponents.TextField {
        id: userNameInput
        Layout.fillWidth: true
        font.pointSize: fontSize + 1
        opacity: 0.5
        text: lastUserName
        visible: showUsernamePrompt
        focus: showUsernamePrompt && !lastUserName //if there's a username prompt it gets focus first, otherwise password does
        placeholderText: i18nd("plasma_lookandfeel_org.kde.lookandfeel", "Username")

        style: TextFieldStyle {
            textColor: "black"
            placeholderTextColor: "black"
            background: Rectangle {
                radius: 100
                color: "white"
            }
        }
    }

    PlasmaComponents.TextField {
        id: passwordBox
        Layout.fillWidth: true
        font.pointSize: fontSize + 1
        opacity: passwordFieldOutlined ? 1.0 : 0.5
        font.family: config.Font || "Noto Sans"
        placeholderText: config.PasswordFieldPlaceholderText == "Password" ? i18nd("plasma_lookandfeel_org.kde.lookandfeel", "Password") : config.PasswordFieldPlaceholderText
        focus: !showUsernamePrompt || lastUserName
        echoMode: TextInput.Password
        readOnly: loginScreen.checkingBiometrics
        revealPasswordButtonShown: hidePasswordRevealIcon
        onAccepted: startLogin(false)

        style: TextFieldStyle {
            textColor: passwordFieldOutlined ? "white" : "black"
            placeholderTextColor: passwordFieldOutlined ? "white" : "white"
            passwordCharacter: config.PasswordFieldCharacter == "" ? "●" : config.PasswordFieldCharacter
            background: Rectangle {
                radius: 100
                border.color: "white"
                border.width: 1
                color: "white"
            }
        }

        Keys.onEscapePressed: {
            mainStack.currentItem.forceActiveFocus();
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

        Keys.onReleased: {
            if (loginButton.opacity == 0 && length > 0) {
                showLoginButton.start()
            }
            if (loginButton.opacity > 0 && length == 0) {
                hideLoginButton.start()
            }
        }

        Connections {
            target: sddm
            onLoginFailed: {
                biometricFallbackTimer.stop()
                loginScreen.checkingBiometrics = false
                passwordBox.selectAll()
                passwordBox.forceActiveFocus()
            }
        }
    }

    Timer {
        id: biometricFallbackTimer
        interval: 20000
        repeat: false
        onTriggered: {
            loginScreen.checkingBiometrics = false
            passwordBox.forceActiveFocus()
        }
    }

    ActionButton {
        Layout.alignment: Qt.AlignHCenter
        Layout.topMargin: PlasmaCore.Units.smallSpacing
        iconSize: PlasmaCore.Units.gridUnit * 2
        fontSize: loginScreen.fontSize - 1
        iconSource: "fingerprint"
        text: loginScreen.checkingBiometrics ? qsTr("Touch the fingerprint sensor") : qsTr("Fingerprint / Face")
        enabled: !loginScreen.checkingBiometrics && loginScreen.loginUsername.length > 0
        onClicked: loginScreen.startLogin(true)
    }

    Image {
        id: loginButton
        source: "assets/login.svgz"
        smooth: true
        sourceSize: Qt.size(passwordBox.height, passwordBox.height)
        anchors {
            left: passwordBox.right
            verticalCenter: passwordBox.verticalCenter
        }
        anchors.leftMargin: 8
        visible: opacity > 0
        opacity: 0
        MouseArea {
            anchors.fill: parent
            onClicked: startLogin(false)
        }
        PropertyAnimation {
            id: showLoginButton
            target: loginButton
            properties: "opacity"
            to: 0.75
            duration: 100
        }
        PropertyAnimation {
            id: hideLoginButton
            target: loginButton
            properties: "opacity"
            to: 0
            duration: 80
        }
    }
}
