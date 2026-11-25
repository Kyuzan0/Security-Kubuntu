/*
    SPDX-FileCopyrightText: 2016 David Edmundson <davidedmundson@kde.org>

    SPDX-License-Identifier: LGPL-2.0-or-later
*/

import QtQuick 2.15
import QtQuick.Layouts 1.15

import org.kde.plasma.core 2.0 as PlasmaCore
import org.kde.plasma.components 3.0 as PlasmaComponents3

FocusScope {
    id: root

    property alias notificationMessage: notificationsLabel.text
    property alias actionItems: actionItemsLayout.children
    property alias actionItemsVisible: actionItemsLayout.visible
    property alias userListModel: userListView.model
    property alias userListCurrentIndex: userListView.currentIndex
    property alias userListCurrentItem: userListView.currentItem
    property bool showUserList: true
    property alias userList: userListView
    property int fontSize: PlasmaCore.Theme.defaultFont.pointSize + 2

    default property alias _children: innerLayout.children

    signal userSelected()

    ColumnLayout {
        id: prompts
        anchors {
            bottom: parent.bottom
            bottomMargin: PlasmaCore.Units.gridUnit * 7
            left: parent.left
            right: parent.right
        }
        spacing: PlasmaCore.Units.smallSpacing

        PlasmaComponents3.Label {
            id: notificationsLabel
            visible: text.length > 0
            font.pointSize: root.fontSize
            Layout.maximumWidth: PlasmaCore.Units.gridUnit * 18
            Layout.alignment: Qt.AlignHCenter
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            font.italic: true
        }

        ColumnLayout {
            Layout.minimumHeight: implicitHeight
            Layout.maximumHeight: PlasmaCore.Units.gridUnit * 10
            Layout.maximumWidth: PlasmaCore.Units.gridUnit * 14
            Layout.alignment: Qt.AlignHCenter

            ColumnLayout {
                id: innerLayout
                Layout.alignment: Qt.AlignHCenter
                Layout.fillWidth: true
                spacing: PlasmaCore.Units.smallSpacing
            }
        }

        Item {
            Layout.alignment: Qt.AlignHCenter
            Layout.topMargin: PlasmaCore.Units.largeSpacing * 1.5
            implicitHeight: actionItemsLayout.implicitHeight
            implicitWidth: actionItemsLayout.implicitWidth

            Row {
                id: actionItemsLayout
                anchors.centerIn: parent
                spacing: PlasmaCore.Units.largeSpacing / 2
            }
        }
    }

    UserList {
        id: userListView
        visible: showUserList && y > 0
        scale: 0.9
        transformOrigin: Item.Center
        anchors {
            bottom: prompts.top
            bottomMargin: PlasmaCore.Units.largeSpacing
            left: parent.left
            right: parent.right
        }
        fontSize: root.fontSize
        onUserSelected: root.userSelected()
    }
}
