' NarratedDeck Studio launcher: starts the app silently (if not already
' running) and opens it in the default browser. No console windows.
Option Explicit
Dim sh, fso, appDir, healthUrl, started, i
Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
appDir = fso.GetParentFolderName(fso.GetParentFolderName(WScript.ScriptFullName))
healthUrl = "http://127.0.0.1:8471/api/system/health"

If Not IsUp(healthUrl) Then
    sh.Run """" & appDir & "\scripts\run-server.bat""", 0, False
    started = False
    For i = 1 To 90
        WScript.Sleep 1000
        If IsUp(healthUrl) Then
            started = True
            Exit For
        End If
    Next
    If Not started Then
        MsgBox "NarratedDeck Studio could not start." & vbCrLf & _
               "Details: " & sh.ExpandEnvironmentStrings("%LOCALAPPDATA%") & _
               "\NarratedDeckStudio\launch-log.txt", vbExclamation, "NarratedDeck Studio"
        WScript.Quit 1
    End If
End If
' Cache-busted URL: even a browser that cached an older copy of the app
' page reloads it fresh after an update.
sh.Run "http://127.0.0.1:8471/?launch=" & DateDiff("s", "01/01/2020", Now()), 1, False

Function IsUp(url)
    On Error Resume Next
    Dim http
    Set http = CreateObject("MSXML2.XMLHTTP")
    http.Open "GET", url, False
    http.Send
    IsUp = (Err.Number = 0) And (http.Status = 200)
    On Error GoTo 0
End Function
