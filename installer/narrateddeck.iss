; Inno Setup script for NarratedDeck Studio
[Setup]
AppName=NarratedDeck Studio
AppVersion=0.1.0
AppPublisher=NarratedDeck
DefaultDirName={autopf}\NarratedDeck Studio
DefaultGroupName=NarratedDeck Studio
OutputBaseFilename=NarratedDeckStudio-Setup-0.1.0
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=lowest

[Files]
Source: "..\dist\NarratedDeckStudio\*"; DestDir: "{app}"; Flags: recursesubdirs

[Icons]
Name: "{group}\NarratedDeck Studio"; Filename: "{app}\NarratedDeckStudio.exe"
Name: "{autodesktop}\NarratedDeck Studio"; Filename: "{app}\NarratedDeckStudio.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; Flags: unchecked

[Run]
Filename: "{app}\NarratedDeckStudio.exe"; Description: "Launch NarratedDeck Studio (first-run setup)"; Flags: postinstall nowait skipifsilent
