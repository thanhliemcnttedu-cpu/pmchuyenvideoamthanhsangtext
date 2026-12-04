; Bộ cài đặt AI Transcribe Desktop (Inno Setup 6). Chạy qua "Dong goi.bat".
#ifndef AppVersion
  #error Thieu /DAppVersion
#endif
#ifndef ModelDir
  #define ModelDir GetEnv("LOCALAPPDATA") + "\AITranscribe\models"
#endif
#ifndef Model
  #define Model "large-v3-turbo"
#endif
#define AppName "AI Transcribe Desktop"
#define AppExe "AI Transcribe Desktop.exe"

[Setup]
AppId={{7C1E5B0A-3F4D-4E57-9B2A-A17C90D4E8B1}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Nguyễn Thanh Liêm
VersionInfoVersion={#AppVersion}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
DisableWelcomePage=no
; Cài cho người dùng hiện tại, không cần quyền quản trị
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\setup
OutputBaseFilename=AI-Transcribe-Desktop-{#AppVersion}-setup
SetupIconFile=..\assets\icons\app.ico
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2/normal
SolidCompression=no
; giao diện tối kiểu Windows 11, băng ảnh riêng, tự chọn cỡ ảnh theo DPI
WizardStyle=modern dark windows11 hidebevels includetitlebar
WizardSizePercent=120,115
WizardImageFile=art\side-1.png,art\side-2.png,art\side-3.png
WizardSmallImageFile=art\small-1.png,art\small-2.png,art\small-3.png

[Messages]
SetupAppTitle=Cài đặt
SetupWindowTitle=Cài đặt - %1
UninstallAppTitle=Gỡ cài đặt
UninstallAppFullTitle=Gỡ cài đặt %1
ButtonBack=< &Quay lại
ButtonNext=&Tiếp tục >
ButtonInstall=&Cài đặt
ButtonCancel=Hủy bỏ
ButtonFinish=&Hoàn tất
ButtonBrowse=&Chọn...
ButtonWizardBrowse=&Chọn...
ButtonNewFolder=Thư mục &mới
ButtonYes=&Có
ButtonNo=&Không
ButtonOK=Đồng ý
ClickNext=Nhấn Tiếp tục để đi tiếp, hoặc Hủy bỏ để thoát.
WelcomeLabel1=Chào mừng đến với trình cài đặt [name]
WelcomeLabel2=Phiên bản [name/ver]%n%n•  Chuyển âm thanh, video thành văn bản ngay trên máy%n•  Thu âm trực tiếp từ micro rồi chép thành chữ%n•  Đánh dấu từ nghe chưa chắc để rà lỗi nhanh%n•  Chạy ngoại tuyến, dữ liệu không rời máy tính%n%nHãy đóng phần mềm nếu đang mở, rồi nhấn Tiếp tục.
WizardSelectDir=Chọn nơi cài đặt
SelectDirDesc=[name] sẽ được cài vào đâu?
SelectDirLabel3=Phần mềm sẽ được cài vào thư mục dưới đây.
SelectDirBrowseLabel=Nhấn Tiếp tục để đi tiếp. Nếu muốn chọn thư mục khác, nhấn Chọn.
DiskSpaceMBLabel=Cần ít nhất [mb] MB dung lượng trống.
DiskSpaceGBLabel=Cần ít nhất [gb] GB dung lượng trống.
WizardSelectTasks=Tùy chọn bổ sung
SelectTasksDesc=Bạn muốn thực hiện thêm việc gì?
SelectTasksLabel2=Chọn các tùy chọn rồi nhấn Tiếp tục.
WizardReady=Sẵn sàng cài đặt
ReadyLabel1=Trình cài đặt đã sẵn sàng cài [name].
ReadyLabel2a=Nhấn Cài đặt để bắt đầu, hoặc Quay lại để thay đổi.
ReadyLabel2b=Nhấn Cài đặt để bắt đầu.
ReadyMemoDir=Nơi cài đặt:
ReadyMemoTasks=Tùy chọn bổ sung:
WizardPreparing=Đang chuẩn bị
WizardInstalling=Đang cài đặt
InstallingLabel=Vui lòng đợi trong khi [name] được cài đặt.
FinishedHeadingLabel=Đã cài đặt xong [name]
FinishedLabelNoIcons=[name] đã được cài vào máy tính của bạn.
FinishedLabel=[name] đã được cài vào máy tính. Mở phần mềm bằng các lối tắt đã tạo.
ClickFinish=Nhấn Hoàn tất để thoát.
ExitSetupTitle=Thoát cài đặt
ExitSetupMessage=Việc cài đặt chưa hoàn tất. Bạn có chắc muốn thoát?
ConfirmUninstall=Bạn có chắc muốn gỡ %1 và toàn bộ thành phần của nó?
UninstalledAll=Đã gỡ %1 khỏi máy tính.

StatusExtractFiles=Đang giải nén và chép tệp...
StatusCreateDirs=Đang tạo thư mục...
StatusCreateIcons=Đang tạo lối tắt...
StatusSavingUninstall=Đang lưu thông tin gỡ cài đặt...
StatusClearDirs=Đang dọn bản cũ...
StatusUninstalling=Đang gỡ %1...

[CustomMessages]
DesktopIcon=Tạo lối tắt trên màn hình Desktop
Extra=Lối tắt:
LaunchApp=Mở {#AppName} ngay
UninstallApp=Gỡ cài đặt {#AppName}

[Tasks]
Name: "desktopicon"; Description: "{cm:DesktopIcon}"; GroupDescription: "{cm:Extra}"

[InstallDelete]
; dọn thư viện của bản cũ khi nâng cấp
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\{#AppName}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; BeforeInstall: AppStage
; mô hình nhận dạng đi kèm để chạy ngoại tuyến ngay sau khi cài
Source: "{#ModelDir}\{#Model}\*"; DestDir: "{app}\models\{#Model}"; Excludes: "model.bin,.complete"; Flags: ignoreversion; BeforeInstall: SetStage(2)
Source: "{#ModelDir}\{#Model}\model.bin"; DestDir: "{app}\models\{#Model}"; Flags: ignoreversion nocompression; BeforeInstall: SetStage(2)
Source: "{#ModelDir}\{#Model}\.complete"; DestDir: "{app}\models\{#Model}"; Flags: ignoreversion; BeforeInstall: SetStage(3)

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\{cm:UninstallApp}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchApp}"; Flags: nowait postinstall skipifsilent

[Code]
// Trang tiến trình: phần trăm cỡ lớn, giai đoạn đang làm, thời gian đã chạy và còn lại.
const
  Accent = $00F7AB4D;   // màu BGR của #4DABF7
  Done = $0097C920;     // #20C997
  Idle = $00908070;

var
  PercentLabel, TimeLabel: TNewStaticText;
  StageLabels: array[0..3] of TNewStaticText;
  StartTick: DWORD;
  Stage: Integer;

function GetTickCount: DWORD;
  external 'GetTickCount@kernel32.dll stdcall';

function NewText(Top, Size: Integer; const Caption: String): TNewStaticText;
begin
  Result := TNewStaticText.Create(WizardForm);
  Result.Parent := WizardForm.InstallingPage;
  Result.Left := 0;
  Result.Top := Top;
  Result.Font.Size := Size;
  Result.Caption := Caption;
end;

procedure ShowStages;
var
  I: Integer;
  Names: array[0..3] of String;
begin
  Names[0] := 'Chuẩn bị';
  Names[1] := 'Chép chương trình';
  Names[2] := 'Cài mô hình nhận dạng giọng nói';
  Names[3] := 'Tạo lối tắt và hoàn tất';
  for I := 0 to 3 do
  begin
    if I < Stage then
    begin
      StageLabels[I].Caption := '✓   ' + Names[I];
      StageLabels[I].Font.Color := Done;
    end
    else if I = Stage then
    begin
      StageLabels[I].Caption := '▶   ' + Names[I];
      StageLabels[I].Font.Color := Accent;
    end
    else
    begin
      StageLabels[I].Caption := '○   ' + Names[I];
      StageLabels[I].Font.Color := Idle;
    end;
  end;
end;

procedure SetStage(Value: Integer);
begin
  if Value > Stage then
  begin
    Stage := Value;
    ShowStages;
  end;
end;

procedure AppStage;
begin
  SetStage(1);
end;

function Clock(Seconds: Integer): String;
begin
  Result := Format('%.2d:%.2d', [Seconds div 60, Seconds mod 60]);
end;

procedure InitializeWizard;
var
  I, Top: Integer;
begin
  WizardForm.ProgressGauge.Height := ScaleY(14);
  Top := WizardForm.ProgressGauge.Top + WizardForm.ProgressGauge.Height + ScaleY(10);
  PercentLabel := NewText(Top, 24, '0%');
  PercentLabel.Font.Style := [fsBold];
  PercentLabel.Font.Color := Accent;
  TimeLabel := NewText(Top + ScaleY(46), 9, '');
  for I := 0 to 3 do
    StageLabels[I] := NewText(Top + ScaleY(76) + I * ScaleY(24), 10, ' ');
  Stage := 0;
  ShowStages;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID = wpInstalling then
    StartTick := GetTickCount;
end;

procedure CurInstallProgressChanged(CurProgress, MaxProgress: Integer);
var
  Percent, Elapsed: Integer;
  Text: String;
begin
  if MaxProgress < 100 then
    exit;
  Percent := CurProgress div (MaxProgress div 100);
  if Percent > 100 then
    Percent := 100;
  PercentLabel.Caption := IntToStr(Percent) + '%';
  Elapsed := (GetTickCount - StartTick) div 1000;
  Text := 'Đã chạy ' + Clock(Elapsed);
  if (Percent >= 5) and (Percent < 100) and (Elapsed >= 2) then
    Text := Text + '   ·   còn khoảng ' + Clock(Elapsed * (100 - Percent) div Percent);
  TimeLabel.Caption := Text;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
    SetStage(4);
end;
